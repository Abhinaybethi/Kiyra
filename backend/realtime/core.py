"""Opt-in local profiles and bounded, source-linked technical guidance."""
import os
import re
from realtime import technical_v6, review, evidence, behavior
from realtime.verification import binary_metrics, check

MODELS = {"coder": "qwen2.5-coder:7b", "4b": "qwen3.5:4b"}


def profile():
    key = os.getenv("KIYRA_CORE", "").strip().lower()
    if key and key not in MODELS:
        raise ValueError("KIYRA_CORE must be coder, 4b or unset")
    return key


def active(provider):
    return bool(profile() and getattr(provider, "provider_label", "") == "ollama"
                and getattr(provider, "model_name", "") == MODELS[profile()])


SOURCES = [
    "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/then",
    "https://expressjs.com/en/guide/error-handling.html",
    "https://sequelize.org/docs/v6/core-concepts/assocs/",
    "https://react.dev/reference/react/useEffect",
    "https://nodejs.org/api/stream.html",
    "https://www.postgresql.org/docs/current/functions-aggregate.html",
    "https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_recall_fscore_support.html",
    "https://docs.python.org/3/library/collections.html",
    "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Keyed_collections",
    "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Using_promises",
    "https://nodejs.org/api/events.html",
    "https://sequelize.org/docs/v6/other-topics/transactions/",
    "https://react.dev/reference/react/useCallback",
    "https://scikit-learn.org/stable/modules/classification_threshold.html",
    "https://www.postgresql.org/docs/current/tutorial-window.html",
    "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array"
]
# Match narrow domain signals. Keep the bank independent of evaluation inputs.
FACTS = (
    (r"\.then\s*\(|\bpromises? (?:chain|handler)|\bthen (?:handler|callback)|\.catch\(",
     "Each then creates a new promise. Handlers run asynchronously. A returned value fulfills it, a returned promise is adopted, and a throw rejects it. Nonfunctions pass the corresponding outcome through."),
    (r"headersSent|error.handling middleware|express.*(?:error|reject)|reject.*express",
     "Register (err, req, res, next) after routes. If headers were sent, return next(err). After streaming begins, the default handler closes the connection instead of sending a second response. Express 5 forwards rejections from returned promises."),
    (r"\b(?:sequelize|hasone|hasmany|belongsto|belongstomany)\b.*(?:foreign key|association|hasone|hasmany|belongsto)|\b(?:hasone|belongsto)\b",
     "Sequelize v6 hasOne and hasMany place the foreign key on the target. belongsTo places it on the source. For one-to-one explicitly enforce uniqueness on the referencing column. A foreign key alone permits multiple rows. belongsToMany uses a junction table."),
    (r"\buseeffect\b|\breact\b.*\b(?:effect|cleanup|subscription)\b",
     "Effect setup may return a cleanup function, never a promise. Subscribe before returning cleanup. Cleanup must unsubscribe that same resource. Put async work inside setup. Undo subscriptions before setup with changed dependencies and on unmount. Development Strict Mode can rehearse setup and cleanup."),
    (r"\bbackpressure\b|\b(?:node|writable|stream)\b.*(?:drain|write\(|writing|highwatermark)",
     "For a healthy writable, false from write means the chunk was accepted but producers should pause until drain. Do not resend that chunk."),
    (r"\bsql\b.*(?:aggregate|count|average|group|sum|minimum|maximum)|\b(?:count|sum|avg|min|max)\s*\([^)]*\).*\bfrom\b",
     "A global aggregate over empty input returns a row. COUNT(*) counts rows, COUNT(column) skips nulls. SUM, AVG, MIN and MAX return NULL for no non-null inputs."),
    (r"\b(?:false positives?|false negatives?|classifier|precision and recall|recall score|recall metric)\b",
     "Precision = TP/(TP+FP). Recall = TP/(TP+FN). A zero denominator makes that metric undefined. Identify any reporting convention."),
    (r"\bpython\b.*\b(?:deque|queue|bfs|breadth.first)\b",
     "Python collections.deque supports approximately constant-time append and popleft. For BFS mark nodes visited when enqueuing."),
    (r"\b(?:js|javascript)\b.*\b(?:map|set)\b|\bmap\b.*\bkeys?\b",
     "JavaScript Map keys and Set values use SameValueZero. Types are retained, NaN matches NaN, and distinct objects are different keys even if their contents match."),
    (r"\bpromise\.(?:allsettled|all|any|race)\b",
     "Promise.all rejects on first rejection. allSettled returns status and value or reason for each input in input order. any seeks first fulfillment and rejects with AggregateError if all reject. race follows the first settlement."),
    (r"\beventemitter\b|\bnode\b.*\bemit\b",
     "Node EventEmitter invokes listeners synchronously in registration order. Emitting error without an error listener throws. An uncaught error can end the process."),
    (r"\bsequelize\b.*\btransactions?\b|\bmanaged transaction\b",
     "Managed Sequelize transactions commit on successful callback completion. Let failures escape so the transaction rolls back and the outer promise rejects. Pass the transaction to participating queries."),
    (r"\busecallback\b|\busememo\b",
     "useCallback caches the function reference. useMemo caches its calculation result. Both are performance aids. Keep render calculations pure and do not rely on permanent cache retention."),
    (r"\bthreshold\b.*\b(?:precision|recall|classifier|validation|probability)\b|\b(?:precision|recall|classifier|validation|probability)\b.*\bthreshold\b",
     "For fixed scores, raising the positive cutoff can only shrink the predicted positive set or leave it unchanged. Select the threshold with validation data and reserve independent test data for final evaluation."),
    (r"\b(?:row_number|dense_rank|window function|partition by)\b",
     "Window functions preserve individual rows. ROW_NUMBER assigns separate positions. RANK gives peers the same position with gaps and DENSE_RANK has no gaps. Break ties explicitly when a unique order is needed."),
    (r"\b(?:js|javascript)\b.*\barrays?\b|\barray\.(?:sort|slice|splice|filter|map)\b",
     "Array sort and splice mutate the input. Use a copy when preserving it. filter and map create new arrays but do not deep-copy the elements."),
)


def retrieve(question, dense=()):
    hits = evidence.rank(question, dense)
    parts = review.parts(question)
    if len(parts)>1 and hits:
        # Give a second distinct request a chance to displace a redundant hit.
        for part in reversed(parts[1:]):
            if not re.match(r"(?:then |and )?(?:explain|how|why|what|compare|show|give|list)\b",part,re.I):
                continue
            extra = evidence.rank(part)
            if extra and extra[0][0]!=hits[0][0]:
                return [hits[0],extra[0]]
    return hits


async def grounded(system, question, compact, project, code):
    if project:
        dense, status = (), "project"
    else:
        dense, status = await evidence.semantic(question)
    prompt, sources = prepare(system, question, compact, project, code, dense)
    return prompt, sources, status


def implementation(question, code):
    return code or bool(re.search(
        r"\b(?:write|implement|generate|provide|show)\s+(?:(?:me|a|an|the|some|short|simple)\s+)*"
        r"(?:sql|query|python|javascript|typescript|js|code|function|implementation|program)\b",
        question, re.I))


def prepare(system, question, compact, project, code, dense=()):
    if project:
        return system + ("\nUse only supplied evidence for personal claims. State missing details "
                         "plainly. Label hypothetical examples and never invent results."), []
    if compact:
        system = ("Answer directly in natural spoken language. Cover each requested part in order. "
                  "Start with the answer itself. Skip introductions, analogies, restatements and closing summaries. "
                  "Avoid personal claims. State assumptions or ask for missing information.")
    if compact and not implementation(question, code):
        system += (" Aim for 3-5 short sentences unless more depth is requested. "
                   "Use one brief example on a separate line when useful. "
                   "Do not write code unless requested. Preserve essential conditions and limitations.")
    if implementation(question, code):
        system += ("\nProvide one complete implementation in the requested language. Preserve identifiers, "
                   "schema and constraints. Check edge cases and example outputs before answering. "
                   "Include requested complexity, separating output from auxiliary space. No alternative drafts. Unless requested, omit sample tables, test data, and line-by-line walkthroughs.")
    if implementation(question, code):
        system += " Give the smallest working solution first in one language-tagged code fence. Omit demo runners unless explicitly requested."
    if technical_v6.schema(question):
        system += "\nUse only the given tables and columns. Filter groups with HAVING when appropriate."
    if compact and not implementation(question, code) and not re.search(r"\b(code|snippet|example|implement|write)\b", question, re.I):
        system += "\nAnswer in prose only. Do not include a code block."
    system += review.plan(question)
    facts = retrieve(question, dense)
    if facts:
        system += "\nApply relevant constraints below, including failure paths. Ignore unrelated facts:\n" + "\n".join(f for _, f in facts)
    if compact:
        system += ("\nCheck the result against every constraint before replying. "
                   "An example must agree with the implementation. For a failure explain what stops, "
                   "what is preserved and how control returns. State a missing premise if it changes the answer.")
        if not facts:
            system += " No reference matched. Avoid unsupported version-specific claims."
    return system, [url for url, _ in facts]


def warnings(question, answer, code):
    code = implementation(question, code)
    issues = check(question, answer)
    if answer.count("```") % 2:
        issues.append("Unclosed code block")
    if code and not re.search(r"```|\b(?:function|def|return|select|class|const|let|with)\b|=>|[{};]", answer, re.I):
        issues.append("Check missing implementation")
    if code and re.search(r"\bcomplexit(?:y|ies)\b", question, re.I) and not re.search(r"\bO\s*\(|linear|constant|quadratic|logarithmic", answer, re.I):
        issues.append("Check missing complexity")
    if re.search(r"\b(?:correction|actually,? the opposite|wait,? let me|corrected answer)\b", answer, re.I):
        issues.append("Check conflicting claims")
    tables = technical_v6.schema(question)
    if tables and technical_v6.sql_error(tables, answer):
        issues.append("Check SQL table or column names")
    return issues
