"""Offline, source-linked technical notes and conservative checks for the V6 trial."""
from contextlib import closing
import os
import re
import sqlite3

# Entries are technical facts, independent of the evaluation bank.
NOTES = (
    (r"\buseeffect\b|\breact\b.*\b(?:effect|subscription|cleanup)\b",
     "https://react.dev/reference/react/useEffect",
     "Include reactive inputs in dependencies. Return cleanup from setup. React cleans up the old values before setup with changed values, and cleans up on unmount."),
    (r"\busememo\b|\breact\b.*\bmemoization\b",
     "https://react.dev/reference/react/useMemo",
     "useMemo caches a calculation across renders while dependencies compare equal via Object.is. It adds comparison and storage overhead. Compute cheap values directly during render."),
    (r"\busestate\b|\breact\b.*\b(?:state|setter|batching|updates)\b",
     "https://react.dev/learn/queueing-a-series-of-state-updates",
     "A render sees a fixed state snapshot. Apply queued replacements and functional updates in order. Each updater receives the preceding queued result."),
    (r"\bnext\s*\(\s*['\"](?:route|router)['\"]|\bexpress\b.*\b(?:next|route|router|middleware|handler)\b",
     "https://expressjs.com/en/guide/using-middleware/",
     "next() forwards control. In a method route next('route') skips its remaining callbacks and seeks another matching route. next('router') exits that router. Sending a response does not return from a JS function."),
    (r"\bexpress\b.*\b(?:body|json|urlencoded|payload)\b|req\.body",
     "https://expressjs.com/en/api.html",
     "Register a matching parser before the handler. express.json() parses JSON, express.urlencoded() parses URL encoded forms. Validate req.body before use."),
    (r"\.then\s*\(|\bpromises?\b",
     "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then",
     "Evaluate JS call arguments immediately. A callable then handler runs asynchronously. A missing or noncallable handler passes the corresponding outcome through. A block with no return yields undefined. Throwing rejects the chained promise."),
    (r"\bunion\b",
     "https://www.postgresql.org/docs/current/sql-select.html",
     "UNION removes duplicate rows. UNION ALL retains all occurrences. Neither guarantees ordering without ORDER BY. The database chooses the physical implementation."),
    (r"\bhaving\b|\bgroup by\b|\b(?:sql|select)\b.*\b(?:count|avg|sum|where|join)\b",
     "https://www.postgresql.org/docs/current/sql-select.html",
     "WHERE filters rows before grouping. HAVING filters resulting groups. A LEFT JOIN keeps unmatched left rows with NULL right columns, which a later WHERE can discard."),
    (r"\bprecision\b|\bfalse positives?\b|\bpredicted positives?\b",
     "https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_score.html",
     "Precision is TP/(TP+FP). With zero predicted positives this ratio is undefined. State any reporting convention explicitly. Recall has a different denominator, TP+FN."),
)

SCHEMA = re.compile(r"\b([A-Za-z_]\w{0,47})\s*\(\s*([A-Za-z_]\w{0,47}(?:\s*,\s*[A-Za-z_]\w{0,47}){0,19})\s*\)", re.ASCII)


def schema(question):
    if not re.search(r"\b(?:sql|query|select)\b", question, re.I):
        return {}
    return {table.lower(): [c.strip().lower() for c in cols.split(",")]
            for table, cols in SCHEMA.findall(question[:2000])
            if ("," in cols or re.search(
                rf"\b(?:for|from|using|table|and|join|with|schema)\s+{re.escape(table)}\s*\(|,\s*{re.escape(table)}\s*\(",
                question[:2000], re.I))
            and table.lower() not in {"count", "avg", "sum", "min", "max", "lower", "upper", "length", "coalesce", "concat", "round", "in", "values", "ifnull", "over", "as"}}


def retrieve(question):
    return [(url, fact) for pattern, url, fact in NOTES
            if re.search(pattern, question[:2000], re.I | re.S)][:2]


def augment(system, question, project=False):
    if os.getenv("KIYRA_V6") != "1":
        return system
    if project:
        return system + "\nUse only supplied project evidence for personal claims. Identify hypothetical examples explicitly. Never invent adoption figures or implementation details."
    facts = [fact for _, fact in retrieve(question)]
    if schema(question):
        facts.append("Use only the listed tables and columns. Give one SQL query. Ask for missing schema if necessary.")
    if not facts:
        return system
    return system + "\nUse relevant facts below. Answer only the requested parts. Omit unrelated tips.\n" + "\n".join(facts)


def sql_error(tables, answer):
    """Prepare a bounded SELECT against an empty database. Never run its bytecode."""
    if not tables or len(tables) > 8:
        return None
    queries = re.findall(r"```(?:sql|sqlite|postgresql)?\s*((?:SELECT|WITH)\b.*?)```", answer, re.I | re.S)
    if not queries and re.match(r"\s*(SELECT|WITH)\b", answer, re.I):
        queries = [answer]
    if not queries:
        return None
    with closing(sqlite3.connect(":memory:")) as db:
        try:
            for name, cols in tables.items():
                db.execute(f'CREATE TABLE "{name}" (' + ','.join(f'"{c}"' for c in cols) + ')')
        except sqlite3.Error:
            return None
        db.set_authorizer(lambda op, *args: sqlite3.SQLITE_OK if op in
                          (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION)
                          else sqlite3.SQLITE_DENY)
        for query in queries[:3]:
            if len(query) > 3000 or query.count("(") > 40 or re.search(r"\b(?:recursive|pragma|attach)\b", query, re.I):
                continue
            try:
                db.execute("EXPLAIN " + query.strip())
            except sqlite3.Error as err:
                if str(err).startswith(("no such table:", "no such column:", "ambiguous column name:")):
                    return str(err)
    return None


async def guard(stream, question, warnings):
    tables = schema(question) if os.getenv("KIYRA_V6") == "1" else {}
    if not tables:
        async for token in stream:
            yield token
        return
    answer = "".join([token async for token in stream])
    error = sql_error(tables, answer)
    if error:
        warnings.append("SQL schema mismatch")
        yield "I couldn't verify this query against the supplied schema. Check " + error.split(": ", 1)[-1] + "."
    else:
        yield answer


def warnings(answer):
    if os.getenv("KIYRA_V6") != "1":
        return []
    if re.search(r"\b(?:correction|corrected answer|wait,? let me|re-evaluate)\b", answer, re.I):
        return ["Possible self-correction. Check the opening claim against the conclusion."]
    return []
