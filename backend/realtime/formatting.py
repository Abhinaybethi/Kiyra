"""Post-processing for answers the candidate reads off the overlay.

The prompts ask for plain speakable text, but small local models still emit
markdown decoration — ``**Thesis:**`` labels, ``### Headings``, ``__bold__``.
The overlay renders the answer verbatim in a Tk ``Text`` widget, so those
markers show up as literal asterisks and hashes on screen.

Prompting the decoration away works but costs answer length (measured: mean
words 185 -> 156 on the same questions), and length is the thing detailed mode
exists to protect. Stripping the markers after generation is lossless: the
words stay, only the syntax goes.

Fenced code blocks are left untouched — ``#`` is a comment character in shell,
Python and YAML, so rewriting lines inside a fence would corrupt real code.
"""
from __future__ import annotations

import re

# ```lang ... ``` — kept verbatim. Non-greedy so adjacent blocks stay separate.
_FENCE = re.compile(
    r"(```[^\n]*\n.*?(?:```|\Z)|~~~[^\n]*\n.*?(?:~~~|\Z))", re.S)

# **bold** / __bold__ -> bold. Applied only outside code fences.
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*|__(?=\S)(.+?)(?<=\S)__", re.S)

# Any leftover paired/unpaired emphasis run ("**", "__", a lone "***").
_STRAY = re.compile(r"\*{2,}|_{2,}")

# "### Heading" -> "Heading". The trailing space is required so an ordinary
# "#1 reason" keeps its hash instead of being read as a heading.
_HEADING = re.compile(r"^[ \t]*#{1,6}(?:[ \t]+|$)", re.M)

# "* item" -> "- item" so bullets read the same as the "- " ones we ask for.
_STAR_BULLET = re.compile(r"^[ \t]*\*[ \t]+", re.M)

# `identifier()` -> identifier(): the backticks are markup, not spoken words.
_INLINE_CODE = re.compile(r"`([^`\n]+)`")

_BLANK_RUN = re.compile(r"\n{3,}")
_INNER_RUN = re.compile(r"[ \t]{2,}")


def _strip_marks(chunk: str) -> str:
    """Remove inline emphasis and heading markup from prose (no code fences)."""
    chunk = _BOLD.sub(lambda m: m.group(1) or m.group(2) or "", chunk)
    chunk = _INLINE_CODE.sub(r"\1", chunk)
    chunk = _HEADING.sub("", chunk)
    chunk = _STAR_BULLET.sub("- ", chunk)
    chunk = _STRAY.sub("", chunk)
    # Removing a marker mid-sentence leaves a double space; keep the line's
    # leading indentation (bullets) but collapse runs inside the text.
    lines = []
    for line in chunk.split("\n"):
        lead = line[:len(line) - len(line.lstrip(" \t"))]
        lines.append(lead + _INNER_RUN.sub(" ", line[len(lead):]))
    return "\n".join(lines)


def plain_answer(text: str) -> str:
    """Return ``text`` with markdown decoration removed, code blocks intact.

    Idempotent: running it twice gives the same result. Never raises — a
    formatting helper must not be able to lose an answer.
    """
    if not text:
        return text or ""
    try:
        out: list[str] = []
        pos = 0
        for match in _FENCE.finditer(text):
            out.append(_strip_marks(text[pos:match.start()]))
            out.append(match.group(0))
            pos = match.end()
        out.append(_strip_marks(text[pos:]))
        cleaned = _BLANK_RUN.sub("\n\n", "".join(out))
        return cleaned.strip()
    except Exception:  # noqa: BLE001 — formatting must never break a turn
        return text


# Characters that can end a sentence.
_SENTENCE_END = ".!?\"')]}"


def trim_dangling_sentence(text: str) -> str:
    """Drop a trailing incomplete sentence.

    When the provider stops on its token cap the answer ends mid-word
    ("...to maintain stability") and the candidate would read a broken
    sentence to the interviewer. This cuts the text back to the last
    complete sentence so the answer always ends cleanly.

    Never trims across an unclosed code fence (that would corrupt the
    block), and never raises — a formatting helper must not lose an answer.
    """
    if not text:
        return text or ""
    try:
        stripped = text.rstrip()
        if not stripped:
            return text
        if stripped[-1] in _SENTENCE_END:
            return text
        if stripped.count("```") % 2 == 1:
            return text  # unclosed fence — leave the block alone
        for i in range(len(stripped) - 1, 0, -1):
            if stripped[i] in ".!?" and stripped[i + 1] in " \n":
                return stripped[:i + 1]
        return text
    except Exception:  # noqa: BLE001 — formatting must never break a turn
        return text


def definition_topics(question: str) -> list[str]:
    """Only short lists of nouns, never comparison or action clauses."""
    match = re.fullmatch(r"\s*(?:what (?:is|are)|what's|define|explain)\s+(.+?)\s*[?.!]*\s*",
                         question or "", re.I)
    if not match:
        return []
    body = match[1]
    if re.search(r"\b(how|why|when|what|which|compare|versus|vs|difference|between|"
                 r"with|code|write|show|give|your|their|my|together|pros|cons|"
                 r"advantages|disadvantages|work|does|do|used|relationship)\b", body, re.I):
        return []
    parts = re.split(r",\s*(?:and\s+)?|\s+and\s+", body, flags=re.I)
    if not 2 <= len(parts) <= 6:
        return []
    names = {"nodejs": "Node.js", "node.js": "Node.js", "expressjs": "Express.js",
             "express.js": "Express.js"}
    names.update({"node js": "Node.js", "express js": "Express.js", "nigex": "Nginx",
                  "nginx": "Nginx", "pm 2": "PM2", "pm2": "PM2", "ec 2": "EC2",
                  "s 3": "S3", "ec2": "EC2", "s3": "S3", "rds": "RDS",
                  "jwt": "JWT", "j w t": "JWT"})
    names.update({"currying": "Currying", "throttling": "Throttling",
                  "throtlling": "Throttling", "throtling": "Throttling",
                  "throttlling": "Throttling", "debouncing": "Debouncing"})
    # Ambiguous typos need a programming context. Never rewrite curl or cURL.
    if re.search(r"\b(?:throt{1,2}l{1,2}ing|debouncing|javascript|closures?)\b", body, re.I):
        names.update({"curring": "Currying", "curing": "Currying"})
    result = []
    for part in parts:
        name = re.sub(r"^(?:a|an|the)\s+", "", part.strip(), flags=re.I)
        if not re.fullmatch(r"[\w.+#-]+(?: [\w.+#-]+){0,3}", name) or len(name) > 48:
            return []
        result.append(names.get(name.lower(), name))
    # Expand shared nouns only for known pairs. Keep unrelated topic lists intact.
    if len(result) == 2:
        for left, right, noun in (("primary", "foreign", "keys"), ("vertical", "horizontal", "scaling")):
            if (result[0].lower(), result[1].lower()) in {
                    (left, right + " " + noun), (right, left + " " + noun)}:
                result[0] += " " + noun
    return result


def topic_answer(text: str, topics: list[str]) -> str:
    """Split even unlabelled prose only at verified topic boundaries."""
    # Normalize common list/heading variants without rewriting code or facts.
    text = re.sub(r"(?m)^\s*[-•]\s+(?=\w)", "\n", text).strip()
    text = re.sub(r"(?im)^\s*(definition|details?|working mechanism)\s*[:–-]?\s*\n",
                  lambda m: ("Definition: " if m[1].lower() == "definition" else "Details: "), text)
    text = re.sub(r"(?im)^(?:detail|working mechanism):\s*", "Details: ", text)
    sections = []
    start = 0
    for topic in topics:
        key = re.escape(topic).replace(r"\.", r"\.?")
        match = re.search(r"(?:^|(?<=[.!?])\s+|\n+)\s*(?:\d+[.)]\s*)?" + key +
                          r"(?=\s|:|$)", text[start:], re.I)
        if not match:
            return text
        pos = start + match.start()
        if sections:
            sections[-1].append(text[start:pos])
        elif text[:pos].strip():
            return text
        start += match.end()
        sections.append([topic])
    sections[-1].append(text[start:])
    out = []
    for name, raw in sections:
        body = re.sub(r"^definition\s*:\s*", "", raw.lstrip(" \t:\n"), flags=re.I)
        if not body:
            return text
        if raw.startswith(" ") and re.match(r"^(is|are|runs|provides|lets|uses|helps)\b", body, re.I):
            body = name + " " + body
        parts = re.split(r"\s+details\s*:\s*", body, maxsplit=1, flags=re.I)
        if len(parts) == 1:
            parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", body, maxsplit=1)
        out.append(name + "\nDefinition: " + parts[0].strip() +
                   ("\nDetails: " + parts[1].strip() if len(parts) > 1 else ""))
    return "\n\n".join(out)


def live_answer(text: str, question: str, qtype: str, requires_code: bool) -> str:
    """Label completed prose only. Never synthesize missing content."""
    if (not text or requires_code or qtype not in ("conceptual", "behavioral")
            or "```" in text or "~~~" in text):
        return text
    # Only remove a matching question echo when real answer text follows.
    if question.strip():
        escaped = re.escape(question.strip().rstrip("?.!").strip())
        text = re.sub(r"^\s*(?:Definition:?\s+)?Current question:\s*" + escaped +
                      r"[?.!]*\s+(?:Working Mechanism:?\s+)?(?=\S)", "", text,
                      count=1, flags=re.I)
    topics = definition_topics(question) if qtype == "conceptual" else []
    if topics:
        return topic_answer(text, topics)
    if qtype == "conceptual":
        text = re.sub(r"(?<!\b[A-Z]\.)(?<!e\.g\.)(?<!i\.e\.)(?<=[.!?])[ \t]+(?=[A-Z])", "\n", text)
    if re.match(r"^(Definition|Answer|Overview|Summary|Approach):?\s*\n", text):
        return text
    if qtype == "behavioral" or re.search(r"\b(your|yourself|you built)\b", question, re.I):
        first, rest = "Answer", "Details"
    elif re.search(r"\b(vs\.?|versus|compare|differences?|differentiate|differs?)\b", question, re.I):
        first, rest = "Overview", "Key Differences"
    elif re.match(r"\s*(what (is|are)|what's|define|explain)\b", question, re.I):
        first, rest = "Definition", "Working Mechanism"
    else:
        first, rest = "Answer", "Explanation"
    if first == "Definition":
        # Keep the first sentence separate even if the model grouped two
        # sentences above a blank line, or started the next line with useState.
        lines = text.strip().split("\n", 1)
        if len(lines) == 2 and lines[0].endswith((".", "!", "?")):
            return f"{first}\n{lines[0]}\n\n{rest}\n{lines[1].lstrip()}"
    parts = re.split(r"\n\s*\n", text.strip(), maxsplit=1)
    if len(parts) == 1:
        parts = re.split(r"(?<!\b[A-Z]\.)(?<=[.!?])\s+(?=[A-Z])", parts[0], maxsplit=1)
    if len(parts) == 1:
        return ("Answer\n" if qtype == "behavioral" else "") + parts[0]
    return f"{first}\n{parts[0]}\n\n{rest}\n{parts[1]}"


def answer_issues(answer: str, question: str, qtype: str, *, require_costs=True) -> list[str]:
    """Cheap structural checks only. Never invent missing facts or rerun inference."""
    issues = []
    if qtype == "conceptual":
        missing = [topic for topic in definition_topics(question)
                   if not re.search(r"(?<!\w)" + re.escape(topic).replace(r"\.", r"\.?")
                                    + r"(?!\w)", answer, re.I)]
        if missing:
            issues.append("Missing topic: " + ", ".join(missing))
    if qtype == "coding":
        if not _FENCE.search(answer):
            issues.append("Missing code block")
        for cost in (("time", "space") if require_costs else ()):
            if not re.search(r"\b" + cost + r"\b", answer, re.I):
                issues.append("Missing " + cost + " complexity")
    if answer.count("```") % 2 or answer.count("~~~") % 2:
        issues.append("Unfinished code block")
    return issues
