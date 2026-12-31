"""Small local reference index. No evaluation files or user data at runtime."""
import ast
import operator
import re
from fractions import Fraction

# One matching term required in each group. Prefer specific rules over broad ones.
REFERENCES = [
    (("sql select avg sum", "null nullable count distinct"),
     "SQL aggregates except COUNT(*) skip NULL inputs. DISTINCT removes duplicates. "
     "WHERE keeps only TRUE. NULL comparisons can yield UNKNOWN. Group on original keys."),
    (("join sequelize", "count pagination limit"),
     "A join may repeat parent rows. Count distinct parent keys with the same filters."),
    (("react usestate useref", "state render usestate useref"),
     "React handlers capture render snapshots. Functional setters consume queued state. "
     "Refs persist without rendering. Effects may return cleanup functions."),
    (("promise promises async await",),
     "Async functions return promises. Await suspends that function. Rejection throws at await. "
     "Promise.all preserves input order and rejects on first rejection without cancelling siblings."),
    (("express router middleware",),
     "Express dispatches middleware in registration order. next(err) selects error handlers "
     "(err, req, res, next). Nested routers inherit parent params with mergeParams enabled."),
    (("javascript js array splice", "array map filter slice splice reduce"),
     "Array map and filter pass value, index, array. Array slice is a shallow copy. "
     "Splice mutates and returns an array of removed elements. Check receiver type."),
    (("precision recall f1",),
     "Precision = TP/(TP+FP). Recall = TP/(TP+FN). F1 = 2TP/(2TP+FP+FN). "
     "Report zero denominators explicitly."),
    (("validation training train test", "leakage tuning split preprocessing"),
     "Fit preprocessing on training data within each fold. Select on validation data. "
     "Reserve test data for final evaluation."),
]

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv}


def arithmetic(question):
    expr = re.sub(r'^(?:calculate|evaluate|what is)\s+', '', question.strip(), flags=re.I)
    expr = expr.rstrip('?. ').strip()
    if not re.fullmatch(r'[0-9 ()+*/-]{1,80}', expr) or not re.search(r'[+*/-]', expr):
        return None

    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return Fraction(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -value(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](value(node.left), value(node.right))
        raise ValueError

    try:
        return str(value(ast.parse(expr, mode='eval').body))
    except (SyntaxError, ValueError, ZeroDivisionError):
        return None


def guidance(question, code):
    result = arithmetic(question)
    if result is not None:
        return f"Exact arithmetic result = {result}. Give that result directly."
    words = set(re.findall(r'[a-z0-9]+', question.lower()))
    notes = [note for groups, note in REFERENCES
             if all(words.intersection(group.split()) for group in groups)]
    parts = ["Give the correct conclusion first. Cover each part once. Omit speculation, "
             "personal claims, alternate solutions and self-correction chatter."]
    if code:
        parts.append("Give one complete fenced implementation in the requested language. "
                     "Check edge cases, output and any requested complexity.")
    elif words & {'prints', 'printed', 'output', 'returns', 'produce'}:
        parts.append("Check each operation in order before giving the exact output and why.")
    elif words & {'compare', 'contrast', 'difference', 'versus', 'vs'}:
        parts.append("Use one shared example to show the distinction.")
    else:
        parts.append("Give a short explanation and a concrete example when useful.")
    return " ".join(parts + notes[:2])
