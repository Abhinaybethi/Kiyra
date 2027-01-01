"""Conservative checks on counts, failure paths and stated complexity."""
import re

SMALL = ("zero one two three four five six seven eight nine ten eleven twelve "
         "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
NUMBERS = {word: i for i, word in enumerate(SMALL)}
NUMBERS.update({word: 10*i for i, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)})


def counts(q):
    # Require an explicit binary label mapping and observed positive support.
    m = re.fullmatch(
        r"(?:a |the )?(?:spam |fraud |binary )?(?:detector|model|classifier) "
        r"(?:labels|marks|classifies|predicts) all (\d{1,8}) \w+ as (\w+)[.,;] "
        r"(\w+) (?:were|are) (\w+)[.,;] with (\w+) (?:as )?positive,? "
        r"(?:give|calculate|find|report) (?:the )?confusion (?:matrix|counts),? precision and recall", q)
    if not m or m[4] != m[5] or (m[2],m[5]) not in {
            ("safe","spam"), ("ham","spam"), ("legitimate","fraud"),
            ("negative","positive"), ("spam","spam"), ("fraud","fraud")}:
        return None
    total = int(m[1])
    actual = int(m[3]) if m[3].isdecimal() else NUMBERS.get(m[3])
    if not total or actual is None or actual > total:
        return None
    if m[2] == m[5]:
        return actual, total-actual, 0, 0
    return 0, 0, total-actual, actual


def metrics(values):
    tp, fp, tn, fn = values
    def rate(denominator):
        return f"{tp}/{denominator} = {tp/denominator:.6g}" if denominator else "undefined (zero denominator)"
    return (f"TP = {tp}, FP = {fp}, TN = {tn}, FN = {fn}.\n"
            f"Precision is {rate(tp+fp)}. Recall is {rate(tp+fn)}.")


def warnings(q, answer):
    a = answer.lower()
    expected = counts(" ".join(q.strip(" ?.").split()))
    if expected:
        for name, value in zip(("tp","fp","tn","fn"),expected):
            if any(int(n) != value for n in re.findall(rf"\b{name}\b[^\w\n]{{0,10}}(\d{{1,10}})\b",a)):
                yield "Confusion counts disagree with predicted and actual totals"
                break
    if "express" in q and ("pipe" in q or "stream" in q) and "fail" in q and "before" in q:
        if not re.search(r"headers|status|\b5\d\d\b",a) or not re.search(
                r"close|destroy|abort|terminat|next\(|disconnect|reset|end the (?:stream|response)",a):
            yield "Distinguish an unsent error response from aborting a committed stream"
    if "writable" in q and "drain" in q and "error" in q:
        if not re.search(r"reject|abort|pipeline|stop waiting|never (?:fire|occur|drain)|"
                         r"do(?:n't| not) (?:keep )?wait|cancel|tear down|destroy|fail (?:the|fast)",a):
            yield "A stream failure must end the wait for drain"
    if "sequelize" in q and re.search(r"one (?:optional )?\w+ rows? per|one.to.one",q):
        for ddl in re.findall(r"create table [^;]+",a):
            if "foreign key" in ddl and not re.search(r"\bunique\b",ddl):
                fk = re.search(r"foreign key\s*\(\s*(\w+)\s*\)",ddl)
                if fk and not re.search(rf"primary key\s*\(\s*{fk[1]}\s*\)|\b{fk[1]}\s+[^,]*primary key",ddl) and "alter table" not in a and "unique index" not in a:
                    yield "Check that DDL enforces uniqueness on the referencing column"
    if "promise" in q and "cache" in q and "reject" in q:
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\w+\.delete\(",re.sub(r"//[^\n]*","",a)):
            yield "Guard eviction in every rejection handler with an identity comparison"
    if "tree" in q and "level" in q and "complexity" in q and "output" in q:
        if not re.search(r"o\(\s*(?:h|height|levels?|d|depth)\s*\)|(?:proportional to|linear in) (?:the )?(?:number of levels|height)",a):
            yield "State output size in terms of tree height separately from queue width"
