"""Bounded evaluators for standalone questions. Never execute submitted code."""
import json
import operator
import re
import sqlite3
from contextlib import closing

INT = r"-?(?:0|[1-9][0-9]{0,8})"
OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul,
       "<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge,
       "===": operator.eq, "!==": operator.ne}
STEP = re.compile(
    rf"\s*\.\s*(map|filter)\(\s*([a-zA-Z])\s*=>\s*\2\s*"
    rf"(===|!==|<=|>=|[+*<>-])\s*({INT})\s*\)")
PREFIX = (r"(?i:(?:(?:in )?(?:javascript|js)[,:]? )?"
          r"(?:(?:what (?:is (?:the )?(?:output|result) of|does)|evaluate|runs|"
          r"prints?|output of|compute) )?)")
SUFFIX = (r"(?i:(?: (?:return|print|produce))?[?.!]?"
          r"(?: (?:explain|give the result and intermediate array|show intermediate steps)\.?)?)")


def javascript(text):
    m = re.fullmatch(PREFIX + r"(?P<expr>\[.*\]\s*\..*?\))" + SUFFIX, text)
    if m:
        literal, rest = m["expr"].split("]", 1)
        entries = literal[1:].strip()
        values = [n.strip() for n in entries.split(",")] if entries else []
        if len(values) > 32 or not all(re.fullmatch(INT, n) for n in values):
            return None
        items = list(map(int, values))
        lines = []
        while rest:
            step = STEP.match(rest)
            if not step or len(lines) >= 6:
                return None
            kind, _, op, n = step.groups()
            if kind == "map" and op in ("+", "-", "*"):
                if op == "-" and "--" in step[0]:
                    return None
                items = [OPS[op](x, int(n)) for x in items]
                if any(abs(x) >= 2**53 for x in items):
                    return None
            elif kind == "filter" and op not in ("+", "-", "*"):
                items = [x for x in items if OPS[op](x, int(n))]
            else:
                return None
            lines.append(f"After {kind} ({op} {n}) → {json.dumps(items)}")
            rest = rest[step.end():]
        return "\n".join(lines)
    m = re.fullmatch(
        rf"(?i:(?:what is logged by |what does )?)Promise\.resolve\(({INT})\)"
        rf"\.then\(([a-zA-Z])\s*=>\s*(\{{\s*(?:return )?)?\2\s*([+*-])\s*({INT})"
        r"(?(3)\s*;?\s*\})\)\.then\(console\.log\)"
        r"(?i:(?: print)?(?: and how do you get (-?[0-9]+))?[?.]?)", text)
    if m:
        start, var, block, op, number, target = m.groups()
        value = OPS[op](int(start), int(number))
        if abs(value) >= 2**53 or (target and str(value) != target) or '--' in text:
            return None
        if block and "return" not in block:
            return (f"It logs undefined. The callback block has no return statement.\n"
                    f"Use .then({var} => {var} {op} {number}) to pass {value} to console.log.")
        return f"It logs {value}. The first callback returns that value to the next handler."


AGG = re.compile(r"(count|sum|avg|min|max)\(\s*(distinct )?([a-z_]+|\*)\s*\)", re.I)


def sql(text):
    m = re.fullmatch(
        rf"(?:in )?sql(?:,)? (?:[a-z_]+ (?:are|is)|(?:values|rows):) "
        rf"(?P<data>\[?(?:{INT}|null)(?:(?:, |,? and )(?:{INT}|null))*\]?)"
        r"[.?] (?:contrast|what (?:are|do)|compute|compare|find) (.+)", text, re.I)
    if not m or m["data"].startswith("[") != m["data"].endswith("]"):
        return None
    vals = re.split(r",? and |, ", m["data"].lower().strip("[]"))
    if len(vals) > 40:
        return None
    tail = re.sub(r"(?: return)?[?.]?(?: explain\.?)?$", "", m[2], flags=re.I)
    parts = re.split(r",? and |, | with | vs ", tail, flags=re.I)
    if not 1 <= len(parts) <= 5:
        return None
    columns, queries = set(), []
    for part in parts:
        item = AGG.fullmatch(part)
        if not item:
            return None
        fn, distinct, column = item.groups()
        if column == "*":
            if fn.lower() != "count" or distinct:
                return None
            queries.append("COUNT(*)")
        else:
            columns.add(column.lower())
            queries.append(fn.upper() + "(" + ("DISTINCT " if distinct else "") + "v)")
    if len(columns) > 1:
        return None
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE sample(v INTEGER)")
        db.executemany("INSERT INTO sample VALUES (?)",
                       [(None if x == "null" else int(x),) for x in vals])
        row = db.execute("SELECT " + ", ".join(queries) + " FROM sample").fetchone()
    lines = [f"{label} = {value if value is not None else 'NULL'}"
             for label, value in zip(parts, row)]
    lines.append("COUNT(*) counts every row. Column aggregates skip NULLs. DISTINCT removes duplicates.")
    return "\n".join(lines)


def solve(question):
    if not question.isascii() or len(question) > 512 or "\n" in question:
        return None
    text = " ".join(question.split())
    return javascript(text) or sql(text)
