"""Bounded checks. Generated Python stays inside the practice interpreter.
JavaScript is parsed only. SQLite executes read-only queries on synthetic data.
"""
import ast
import asyncio
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing

FENCE = chr(96)*3
BLOCK = re.compile(FENCE+r"([\w+-]*)[ \t]*\n(.*?)"+FENCE, re.S)
SAFE_FUNCTIONS = {"count","sum","avg","min","max","coalesce","abs","round","lower","upper",
                  "length","ifnull","nullif","row_number","rank","dense_rank","lag","lead"}
MESSAGES = {
    "mismatch":"Returned values disagree with the supplied examples",
    "syntax":"Check code syntax in the requested language",
    "schema":"Query references a missing or ambiguous name",
}


def examples(question):
    cases = []
    for line in question[:4000].splitlines():
        m = re.fullmatch(r"\s*(?:assert\s+)?solve\((.{1,220})\)\s*(?:==|->|=>)\s*(.{1,220})\s*",line)
        if m:
            try:
                pair = [ast.literal_eval(v.strip()) for v in m.groups()]
            except (SyntaxError,ValueError,RecursionError):
                return []
            if not all(type(v) in (int,str,bool,type(None)) or
                       (type(v) is list and all(type(t) in (int,str) for t in v)) for v in pair):
                return []
            cases.append(pair)
    return cases[:16]


def sql(source, tables, fixture):
    if not tables or len(tables)>8 or not re.match(r"(?i)^(select|with)\b",source):
        return "unchecked"
    if len(source)>3000 or source.count("(")>40 or re.search(r"(?i)\brecursive\b",source):
        return "unchecked"
    with closing(sqlite3.connect(":memory:")) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,65536)
        db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH,50)
        db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN,64)
        for name,cols in tables.items():
            if not cols or not all(re.fullmatch(r"[a-zA-Z_]\w*",s) for s in [name,*cols]):
                return "unchecked"
            db.execute(f'CREATE TABLE "{name}" ('+",".join(f'"{c}"' for c in cols)+")")
            if fixture:
                db.executemany(f'INSERT INTO "{name}" VALUES ('+",".join("?" for _ in cols)+")",
                               fixture["tables"].get(name,[]))
        db.execute("PRAGMA query_only=ON")
        def allow(op, obj, fn, *_):
            if op in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ) or (
                    op==sqlite3.SQLITE_FUNCTION and fn in SAFE_FUNCTIONS):
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        db.set_authorizer(allow)
        db.set_progress_handler(lambda: 1,100000)
        try:
            rows = [list(r) for r in db.execute(source).fetchmany(257)]
        except sqlite3.Error as err:
            if str(err).startswith(("no such column:", "no such table:", "ambiguous column name:")):
                return "schema"
            return "unchecked"
        if not fixture:
            return "empty-schema-only"
        if len(rows)>256:
            return "unchecked"
        expected = fixture["expected"]
        if not fixture.get("ordered",False):
            rows,expected = sorted(rows,key=repr),sorted(expected,key=repr)
        return "examples-pass" if rows==expected else "mismatch"


def worker(lang,source,question,fixture):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    if lang in {"py","python"}:
        from practice.checker import check
        try:
            ast.parse(source)
        except SyntaxError:
            return "syntax"
        cases = fixture["cases"] if fixture else examples(question)
        if not cases:
            return "syntax-only"
        ok,reason = check(source,cases)
        return "examples-pass" if ok else "mismatch" if reason.startswith("x=") else "unchecked"
    if lang in {"sql","sqlite"}:
        from realtime.technical_v6 import schema
        return sql(source,schema(question),fixture)
    return "unchecked"


def verify(question,answer,fixture=None):
    if len(answer)>12000:
        return "unchecked"
    blocks = BLOCK.findall(answer)
    if not blocks:
        if re.match(r"(?i)^\s*(select|with)\s",answer) and "sql" in question.lower():
            blocks = [("sql",answer)]
        elif answer.lstrip().startswith("def ") and "python" in question.lower():
            blocks = [("python",answer)]
        else:
            return "unchecked" if fixture or FENCE in answer else "no-code"
    if len(blocks)!=1:
        return "unchecked"
    lang,source = blocks[0]
    lang,source = lang.lower(),source.strip()
    if not source:
        return "unchecked"
    try:
        with tempfile.TemporaryDirectory() as folder:
            if lang in ("js","javascript","mjs"):
                node = shutil.which("node")
                if not node:
                    return "unchecked"
                mode = "module" if lang=="mjs" or re.search(r"(?m)^\s*(import|export) ",source) else "commonjs"
                proc = subprocess.run([node,"--check","--input-type="+mode,"-"],cwd=folder,
                                      input=source.encode(),capture_output=True,timeout=2)
                return "syntax-only" if not proc.returncode else (
                    "syntax" if b"SyntaxError" in proc.stderr else "unchecked")
            if lang not in ("py","python","sql","sqlite"):
                return "unchecked"
            proc = subprocess.run([sys.executable,"-I",str(Path(__file__).resolve())],
                                  input=json.dumps([lang,source,question[:4000],fixture]),
                                  text=True,capture_output=True,timeout=2,cwd=folder,check=True)
            return proc.stdout.strip() or "unchecked"
    except (OSError,subprocess.SubprocessError):
        return "unchecked"


async def inspect_answer(question,answer,report):
    digest = hashlib.sha256(answer.encode()).hexdigest()
    if report.get("checked_digest")!=digest:
        report["behavior"] = await asyncio.to_thread(verify,question,answer)
        report["checked_digest"] = digest
    result = report["behavior"]
    return [MESSAGES[result]] if result in MESSAGES else []


if __name__=="__main__":
    print(worker(*json.load(sys.stdin)))
