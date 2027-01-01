"""Bounded checks for Core. Treat model output as data and never execute snippets."""
import ast
import re
from realtime import invariants


def binary_metrics(question):
    """Only resolve unambiguous binary all-negative predictions and known support."""
    q = " ".join(question.lower().strip(" ?.").split())
    if len(q) > 300:
        return None
    values = invariants.counts(q)
    if values is not None:
        return invariants.metrics(values)
    match = re.fullmatch(
        r"(?:explain|calculate|find|what are|what is|compute) (?:the )?"
        r"(?:precision and recall|recall and precision) (?:if|when|for) "
        r"(?:a |the |my )?(?:binary )?(?:classifier|model) "
        r"(?:never predicts (?:a )?positives?|predicts (?:only negatives?|no positives?)|"
        r"(?:always )?predicts (?:everything|all (?:samples|examples)) (?:as )?negative)"
        r",? (?:but|and|while) (?:the |our )?(?:dataset|data|test set) "
        r"(?:contains|has|includes) (some |no |[0-9]{1,8} )?(?:actual )?"
        r"(?:positives|positive (?:cases|examples|samples|instances))", q)
    if not match:
        return None
    count = (match[1] or "").strip()
    empty = count == "no" or (count.isdecimal() and int(count) == 0)
    precision = "Precision is undefined because there are no predicted positives (TP = FP = 0)."
    if empty:
        return precision + "\nRecall is also undefined because there are no actual positives (TP + FN = 0)."
    missed = str(int(count)) if count.isdecimal() else "all"
    return (precision + "\nRecall is 0 because the classifier missed " + missed +
            " actual positives. TP / (TP + FN) is zero with FN > 0.\n"
            "A reported precision of 0 here is a convention.")


def js_checks(body):
    issues = []
    # Match a cleanup function followed by setup in the same effect, without
    # crossing an intervening conditional or a second effect.
    if re.search(r"(?:React\.)?useEffect\s*\(\s*\(\s*\)\s*=>\s*\{\s*"
                 r"return\s*\(\s*\)\s*=>\s*\{(?:[^{}]|\{[^{}]*\})*\}\s*;?\s*"
                 r"(?:const\b|let\b|var\b|[a-zA-Z_$][\w$.]*\s*\()", body):
        issues.append("Unreachable effect setup: subscribe before returning cleanup")
    if re.search(r"\bnew Sequelize\s*\(", body) and re.search(
            r"(?:import|const|let|var)\s*\{[^}]*\}\s*(?:from\s*|=\s*require\(\s*)['\"]sequelize", body):
        if not re.search(r"(?:\bimport\s+Sequelize\b|\b(?:const|let|var)\s+Sequelize\b|"
                         r"\{[^{}]*\bSequelize\b[^{}]*\}\s*(?:from|=))", body):
            issues.append("Missing Sequelize constructor import")
    if re.search(r"\bsetTimeout\s*\([^;\n]*\)\.then\s*\(", body):
        issues.append("Check .then on timer handle")
    if re.search(r"\b(\w+\.write\(\w+\))\s*;\s*if\s*\(\s*!\s*\1\s*\)", body):
        issues.append("Duplicate write before backpressure check")
    return issues


def check(question, answer):
    q = question.lower()[:3000]
    a = answer[:12000]
    issues = list(invariants.warnings(q, a))
    for lang, body in re.findall(r"~~~(\w*)[ \t]*\n(.*?)~~~", a.replace(chr(96)*3, "~~~"), re.S):
        if lang.lower() in ("js", "jsx", "javascript", "ts", "tsx", "typescript", ""):
            body = re.sub(r"(?m)^\s*//[^\n]*", "", body)
            issues.extend(js_checks(body))
        elif lang.lower() in ("python", "py"):
            try:
                tree = ast.parse(body)
            except (SyntaxError, ValueError, RecursionError):
                issues.append("Check Python syntax")
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if any(isinstance(stmt, (ast.Return, ast.Raise)) for stmt in node.body[:-1]):
                        issues.append("Check unreachable Python statements after return or raise")
            if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "deque"
                   for n in ast.walk(tree)) and not re.search(r"\bimport\b[^\n]*\bdeque\b|\bdeque\s*=", body):
                issues.append("Check missing deque import")
    if re.search(r"\b(?:one.to.one|one \w+ per \w+|hasone)\b", q) and "sequelize" in q:
        if not re.search(r"\b(?:unique|uniqueness|primarykey|primary key on the foreign key)\b", a, re.I):
            issues.append("Check one-to-one uniqueness on the foreign key")
    if "express" in q and ("stream" in q or "headerssent" in q):
        if re.search(r"do not interfere with ongoing responses|send an appropriate error response", a, re.I):
            issues.append("After headers are sent, default error handling can close the connection")
    if "backpressure" in q and "writable" in q:
        if not re.search(r"\bdrain\b", a, re.I):
            issues.append("Missing drain event")
        if not re.search(r"\b(?:accepted|queued|buffered|already written)\b", a, re.I):
            issues.append("Clarify that the last chunk was already accepted")
    if "tree" not in q and "complexity" in q and "return" in q and re.search(r"\bO\(w\)", a):
        if not re.search(r"(?:output|result|returned).{0,50}O\([^)]+\)|O\([^)]+\).{0,50}(?:output|result|returned)", a, re.I):
            issues.append("Check space for the returned output separately")
    if "cache" in q and "promise" in q and "reject" in q and "newer" in q:
        if ".has(" in a and ".get(" in a and not re.search(r"===|!==|identity|same promise", a, re.I):
            issues.append("Check promise identity before evicting a rejected entry")
    if "subscription" in q and "useeffect" in q and "fetch(" in a and not re.search(
            r"\b(?:subscribe\w*|WebSocket|EventSource|addEventListener)\s*\(", a, re.I):
        issues.append("A single fetch may not implement a live subscription")
    labels = re.search(r"\ball (?:\d+ )?\w+ as (\w+)\b.*?\bwith (\w+) (?:as )?positive\b", q)
    if labels and labels[1] != labels[2] and not any("Confusion counts" in issue for issue in issues):
        if re.search(r"(?i)\b(?:TP|FP)\b\W{0,8}[1-9]\d*\b", a):
            issues.append("No positive predictions implies TP and FP must both be zero")
    if "binary tree" in q and "level" in q and "output complexity" in q:
        if re.search(r"completely unbalanced|skewed", a, re.I) and "O(w)" not in a:
            issues.append("Check queue width versus number of output levels")
    return list(dict.fromkeys(issues))
