"""Extract a spoken task without dropping clauses after the first question."""
import re
from realtime.mern import spoken_terms

_SWITCH = re.compile(
    r"(?:^|[.!?]\s+)(?:(?:let's|let us)\s+(?:move (?:on )?to (?:the )?|go to (?:the )?))?"
    r"(?:next question|one last question|moving on|let's move on|let's get started|let us move on)"
    r"\s*[.:!?,-]+\s*", re.I)
_PERSONAL = re.compile(
    r"\b(?:did you (?:actually |personally )?(?:build|run|implement|measure|verify)|"
    r"how did your agent|what you (?:personally )?built|how many (?:real )?users|you (?:ship(?:ped)?|solved)|"
    r"actually broke|your role|introduce yourself|your (?:eval|evaluation) setup)\b", re.I)
_NON_AI = re.compile(r"\b(?:non[ -]?ai|outside (?:of )?ai|unrelated to ai)\b", re.I)
_TRACE = re.compile(r"\b(?:silent(?:ly)?|wrong|empty|incorrect)\b", re.I)


def focus(text):
    if "```" in text or "~~~" in text:
        return text
    for marker in reversed(list(_SWITCH.finditer(text))):
        tail = text[marker.end():].strip()
        if len(tail.split()) >= 3:
            text = tail
            break
    if re.search(r"\b(?:prompt|model|agent|comparisons?)\b", text, re.I):
        text = re.sub(r"\bevil setup\b", "evaluation setup", text, flags=re.I)
    if re.search(r"\b(?:express|route|query parameters)\b", text, re.I):
        text = re.sub(r"\broot parameters\b", "route parameters", text, flags=re.I)
    text = re.sub(r"\ba sync(?:,? (?:and )?)(?:a weight|await)\b", "async/await", text, flags=re.I)
    text = re.sub(r"\b(node|express)[?,.] +js\b", r"\1.js", text, flags=re.I)
    text = re.sub(r"\bpackage,? jason\b", "package.json", text, flags=re.I)
    if re.search(r"has\s*one|belongs\s*to", text, re.I):
        text = re.sub(r"\b(?:ensequilies|in (?:sequilies|sqles))\b", "in Sequelize", text, flags=re.I)
    return spoken_terms(text)


def personal(text):
    return bool(_PERSONAL.search(text) or _NON_AI.search(text))


def route_experience(question, analysis):
    # "Did you build a test set?" asks for evidence, not an implementation.
    explicit_code = re.search(
        r"\b(?:write|show|provide|generate|implement)\b.{0,45}\b"
        r"(?:code|function|query|program|snippet|implementation|algorithm)\b",
        question, re.I)
    if personal(question) and not explicit_code:
        analysis.requires_code = False
        analysis.intent = "behavioral"
        analysis.question_type = "behavioral"


def task_prompt(system, user, question, analysis):
    if analysis.requires_code:
        return system, user
    rules = []
    if len(question.split()) >= 24 or question.count("?") >= 2:
        rules.append("Answer each requested part in order, one short paragraph per part. "
                     "Treat interviewer feedback as context only. Skip recaps and definitions unless asked.")
    if personal(question):
        rules.append("Answer the specific experience question directly. No sample code. "
                     "Use only verified candidate facts. Prior generated answers are not evidence. "
                     "Explicitly flag missing user counts, personal actions, incidents or results when asked. "
                     "Never turn an example, job requirement or proposed plan into past experience.")
    if re.search(r"\b(?:agent|harness)\b", question, re.I) and re.search(r"\btools?\b", question, re.I):
        rules.append("Cover tool selection, argument validation, failure handling and how memory "
                     "is read or updated. Distinguish proposed safeguards from verified implementation.")
    if _NON_AI.search(question):
        rules.append("Exclude AI, audio, speech and model examples. Choose one verified database, "
                     "concurrency or infrastructure problem. Explain the constraint, fix and verification. "
                     "If there is no documented incident, say so and label any illustration hypothetical.")
    if _TRACE.search(question) and re.search(r"\b(?:agent|alerts?|trac\w+)\b", question, re.I):
        rules.append("For silent failures explain why latency misses wrong outputs. Trace request ID, "
                     "prompt and model versions, retrieved document IDs, tool status and output checks. "
                     "Alert on empty answers and failed quality checks. Compare a failing trace with a good one, "
                     "isolate the first divergence, replay sanitized inputs and verify the fix on regression cases.")
    if re.search(r"\b(?:eval\w*|comparisons?|got better)\b", question, re.I):
        rules.append("Separate tests actually run from a proposed evaluation. Distinguish unit test "
                     "pass counts from answer quality. Compare baseline and candidate on identical held-out "
                     "cases, score task success and inspect regressions.")
    if not rules:
        return system, user
    return (system + "\n" + "\n".join(rules),
            user + "\n\nCurrent task (cover every clause):\n" + question)


_COUNT = re.compile(
    r"\b(?:\d[\d,]*(?:\.\d+)?[km]?|(?:hundreds|thousands|millions) of)\s+"
    r"(?:(?:daily|monthly|active|real|paying)\s+)*users\b", re.I)


async def check_usage(stream, question, evidence):
    """Only hold usage claims for review on personal adoption questions."""
    if not re.search(r"\b(?:how many (?:real |active )?users|shipped to|ship to real users|user count)\b", question, re.I):
        async for token in stream:
            yield token
        return
    pending = ""
    for_check = " ".join(evidence.lower().split())
    async for token in stream:
        pending += token
        while (boundary := re.search(r"(?<=[.!?])\s+|\n+", pending)):
            sentence, pending = pending[:boundary.end()], pending[boundary.end():]
            yield _verified_count(sentence, for_check)
    if pending:
        yield _verified_count(pending, for_check)


def _verified_count(sentence, evidence):
    if any(" ".join(m.group().lower().split()) not in evidence for m in _COUNT.finditer(sentence)):
        return "The available project records do not verify a user count.\n"
    return sentence
