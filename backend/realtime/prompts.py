#!/usr/bin/env python
"""Shared prompt builders for the real-time assistance path.

Supports per-question-type prompting: conceptual, coding, behavioral,
debugging, and SQL each get tuned length, structure, and output rules so the
model produces the right answer shape for the question type.
"""
from __future__ import annotations

import re

# Per-type length targets. Coding answers need room for code blocks +
# complexity + edge cases; conceptual stays tight for speak-aloud speed.
#
# These are WORD counts. The matching token caps live in
# `config.answer_max_tokens_by_type` and must be sized from them. Plain prose runs
# ~1.2 tokens/word and code ~1.6, so a cap set below the word band's top
# truncates the answer mid-sentence (the "?maintain stability" bug).
_LENGTH_TARGETS = {
    "coding": ("220-300 words", "180 words",
               "a one-sentence thesis naming the approach; a fenced code block "
               "with correct, runnable code; time/space complexity stated "
               "explicitly; one concrete usage example; edge cases or gotchas"),

    "debugging": ("180-230 words", "140 words",
                  "the likely root cause in one sentence; the fix with a code "
                  "snippet; why the fix works; how to verify; prevention for "
                  "next time"),

    "sql": ("160-210 words", "130 words",
            "the direct SQL answer; the query in a fenced code block; how the "
            "query works (joins, filters, indexes); one optimization tip; one "
            "edge case (NULLs, duplicates)"),
}


def spoken_length(mode: str) -> str:
    return {"short": "2-4 sentences", "medium": "70-110 words"}.get(
        mode, "150-190 words")


def _length_note(qtype: str, mode: str = "detailed") -> str:
    if qtype == "coding":
        return "Prioritize correctness and runnable code. Keep the explanation brief."
    if qtype in _LENGTH_TARGETS:
        words, _, parts = _LENGTH_TARGETS[qtype]
        return f"Aim for {words}. Cover {parts}. Finish cleanly."
    detail = (
        "Use situation, task, action and result in order when supported. Otherwise "
        "explain how you would approach it."
        if qtype == "behavioral" else
        "Explain how it works. Cover every requested part in order before "
        "giving one brief example. For lists, explain each item in a short "
        "sentence. Skip code unless requested. For comparisons, "
        "state the main difference first and when to choose each option."
    )
    return (f"For complex questions aim for {spoken_length(mode)}. Simple answers can be shorter. Open with one direct sentence, "
            f"then a blank line. {detail} Use short spoken sentences and "
            "natural contractions. Skip filler and unsupported numbers. "
            "Stop once the question is answered.")


def realtime_system(mode: str = "detailed", *,
                    requires_code: bool = False,
                    qtype: str = "conceptual", question: str = "") -> str:
    """Keep spoken answers concise and reserve code budgets for code tasks."""
    if requires_code and qtype not in _LENGTH_TARGETS:
        qtype = "coding"

    length_note = _length_note(qtype, (mode or "detailed").lower())

    body = (
        "Answer the interview question directly in natural spoken language.\n"
        f"{length_note}\n"
        "GROUNDING (PRIMARY RULE): Use first person for verified experience. "
        "NEVER invent projects, tools, roles, metrics or outcomes. Keep projects "
        "separate. If evidence is missing, state the gap briefly and describe "
        "a hypothetical approach only if useful.\n"
        "FOLLOW-UPS & CONTINUITY: Resolve references using ACTIVE TOPIC and "
        "PREVIOUS CONTEXT and RECENT CONVERSATION. Remain factually consistent: "
        "never contradict verified facts and never restate or continue an earlier answer. "
        "Drop unrelated history on topic changes. Avoid phrases like 'according to the resume'.\n"
        "OUTPUT: plain text only for prose. Separate distinct topics with a "
        "blank line. No headings, citations, emoji, preamble or meta commentary."
    )

    if mode == "detailed" and qtype in {"conceptual", "behavioral"} and not requires_code:
        body += ("\nHard minimum 130 words only for explicitly requested in-depth "
                 "explanations with enough evidence. Never pad simple answers.")
    if qtype == "conceptual" and not requires_code and re.search(
            r"\b(system design|design (?:a|an|the) (?:scalable|distributed)|architecture of)\b",
            question or "", re.I):
        body += ("\nExplain architecture, components and data flow in order, "
                 "then the main bottleneck and one trade-off.")
    if requires_code or qtype in ("coding", "debugging", "sql"):
        body += _coding_system_override(qtype)

    elif question and qtype == "conceptual":
        from .formatting import definition_topics
        topics = definition_topics(question)
        if topics:
            template = "\n\n".join(f"{name}\nDefinition: ...\nDetails: ..." for name in topics)
            body = (
                "Answer each topic in order using exactly the plain text template below. "
                "Replace each ellipsis with one short spoken sentence. Define the term, "
                "then explain its specific role or mechanism with a practical detail. "
                "Start with the first topic. Never repeat the question or its metadata. "
                "No code, intro, comparison, summary, Markdown or personal claims.\n" + template
            )
    return body


def _coding_system_override(qtype: str = "coding") -> str:
    """Coding directive injected into SYSTEM role - highest authority.

    Mandates a fenced code block plus complexity/edge-case analysis so the
    candidate can copy-paste and run. The generic 'plain text only' rule
    applies to surrounding prose only.
    """
    qtype = qtype or "coding"

    if qtype == "sql":
        return (
            "\n\nSQL QUESTION OVERRIDE (ACTIVE): your answer MUST contain a "
            "fenced SQL code block (```sql ... ```) that is correct and "
            "runnable, plus: a one-sentence intro, how the query works "
            "(joins/filters/indexes), one optimization tip, and one edge case "
            "(NULLs, duplicates, empty sets). The surrounding prose follows "
            "'plain text only'."
        )

    if qtype == "debugging":
        return (
            "\n\nDEBUGGING QUESTION OVERRIDE (ACTIVE): your answer MUST name "
            "the likely root cause in one sentence, provide a fenced code "
            "block with the fix, explain why the fix works, how to verify it, "
            "and one prevention tip. The surrounding prose follows "
            "'plain text only'."
        )

    return (
        "\n\nCODING QUESTION OVERRIDE (ACTIVE): Name the efficient approach "
        "and why it fits the constraints in one sentence. The answer MUST contain a fenced code "
        "block with runnable code in the requested language. Include one usage "
        "example with a short dry run, expected output and an edge case. Define input "
        "size. Explain time complexity and auxiliary space complexity in Big O "
        "from the actual operations and storage, including recursion. Distinguish "
        "average and worst case when they differ. Account for output separately."
    )


_DEFINITION_GUIDE = (
    "Use the headings Definition, Working Mechanism and Example on separate lines. "
    "Define the term directly in one sentence. Give two or three distinct details about "
    "how it works and why it matters. Put each sentence on a new line. "
    "Give one concrete example and explain its result. Use a short snippet only if useful. "
    "Aim for 60-90 words. No personal claims, question echo or closing summary."
)


def live_prose_request(system, user, cap, *, question, analysis, resolution, qtype):
    """Limit simple, self-contained definitions only. Keep full context for projects."""
    if (qtype == "conceptual" and getattr(analysis, "question_type", "") == "sql_concept"
            and not analysis.requires_code and not analysis.project_related and not resolution.followup
            and not re.search(r"\b(my|our|your|you|project|resume|experience|detailed|depth)\b", question, re.I)):
        return (_DEFINITION_GUIDE + " Only discuss SQL tuning or edge cases if asked.",
                question, min(cap, 190))
    if (qtype != "conceptual" or analysis.requires_code or analysis.project_related
            or analysis.intent not in ("technical_concept", "general")):
        return system, user, cap
    from .formatting import definition_topics
    text = question.strip().rstrip("?.!").strip()
    if not resolution.followup and re.fullmatch(r"(?:compare |(?:what is )?the difference between )?"
                    r"(?:nginx|engine x) (?:and|vs\.?|versus) pm\s*2", text, re.I):
        return ("Explain two complementary roles in a Node.js deployment. "
                "Nginx is a web server and reverse proxy forwarding HTTP requests. "
                "PM2 manages the Node.js process and can restart it on failure. "
                "Show the request path without placing PM2 in the HTTP path. No personal claims.",
                question, min(cap, 150))
    if re.search(r"\b(my|your|our|you|project|resume|experience|detail|detailed|"
                 r"depth|deep|code|compare|difference|architecture|design|steps|"
                 r"advantages|disadvantages|example of my)\b", text, re.I):
        return system, user, cap
    topics = definition_topics(text)
    if topics and not resolution.followup:
        # Keep the normalized names and technical notes, omit unrelated history.
        _, marker, instructions = user.rpartition("\n\nTOPICS:\n")
        if marker:
            user = marker.strip() + "\n" + instructions
        return system + "\nUse 8-14 words per line. Stop after the last Details line.", user, min(cap, 80*len(topics))
    if resolution.followup:
        if (resolution.referent and re.fullmatch(
                r"give (?:me )?an example of (?:the )?(?:first|second|third|last) "
                r"(?:one|topic|term|technique|option)", text, re.I)):
            return ("Name the requested concept and give one concrete practical example. "
                    "Two short sentences, no code or personal claims.",
                    resolution.resolved_question, min(cap, 96))
        return system, user, cap
    if re.fullmatch(r"(?:what is|what's|define|explain)\s+(?:the )?(?:pm\s*2|p m two|pm two)", text, re.I):
        return (_DEFINITION_GUIDE + " Define PM2 as a process manager for Node.js. "
                "Explain monitoring and automatic restarts after a crash. "
                "A restart does not fix the underlying bug. No personal claims.",
                "What is PM2?", min(cap, 190))
    # The list parser intentionally skips single terms. Normalize only
    # standalone definition requests, after the context and follow-up guards.
    if re.fullmatch(r"(?:what is|what's|define|explain)\s+(?:(?:a|an|the)\s+)?"
                    r"(?:nginx|nigex|ngnix|ngix|engine x)", text, re.I):
        return (_DEFINITION_GUIDE + " Define Nginx. "
                "Use these facts: Nginx is a web server and reverse proxy. "
                "It can serve static files or forward requests to an application server. "
                "Trace one API request through the proxy.",
                "What is Nginx?", min(cap, 190))
    if (re.fullmatch(r"(?:what is|what's|define|explain) [\w.+#-]+(?: [\w.+#-]+){0,4}", text, re.I)
            and not re.search(r"\b(and|or|how|why|when|vs|versus|with|between)\b", text, re.I)):
        return _DEFINITION_GUIDE, question, min(cap, 190)
    return system, user, cap


def build_user_prompt(question: str, candidate_name: str, context: str = "",
                      qtype: str = "conceptual") -> str:
    context_block = (
        "\n\nCandidate context (use only if directly relevant):\n{context}"
        if context else ""
    ).format(context=context)

    type_hint = f"\nQuestion type: {qtype}" if qtype else ""

    return (
        f"Interviewer question: {question}{type_hint}"
        f"\nCandidate: {candidate_name}"
        f"{context_block}\n\nGive the answer."
    )


def qtype_for_question(question: str) -> str:
    """Heuristic question-type detection without an LLM call.

    Returns one of: conceptual, coding, behavioral, debugging, sql.

    Used to pick length targets, RAG depth, temperature, and system prompt.
    """
    q = (question or "").lower()

    if re.search(r"\b(tell me about yourself|describe a time|tell me about a time|"
                 r"why should we hire|your (strengths?|weakness(?:es)?))\b", q):
        return "behavioral"

    if re.search(r"\b(debug|fix|troubleshoot|not working|why does it fail|"
                 r"root cause|segfault|segmentation fault|stack trace)\b", q):
        return "debugging"

    task = re.search(r"\b(write|show|give|implement|create|build|generate|code|"
                     r"find|fetch|list|get|return|calculate|print)\b", q)

    if re.search(r"\b(sql|query|queries|select|joins?|group by|order by)\b", q):
        if task or re.search(r"\b(select .* from|sql to|query to)\b", q):
            return "sql"

    if re.search(r"\b(implement|write code|code example|snippet|reverse an? array)\b", q):
        return "coding"

    if task and re.search(r"\b(function|program|algorithm|array|linked list|code|class|method)\b", q):
        return "coding"

    if re.search(r"\b(challenge|conflict|failure|success)\b", q) and "you" in q:
        return "behavioral"

    return "conceptual"


def answer_type(question, analysis):
    """A language mention alone must never select the SQL query template."""
    kind = qtype_for_question(question)
    if analysis.intent == "sql":
        if analysis.requires_code or kind == "sql":
            return "sql"
        return "conceptual"
    if analysis.intent in ("debugging", "behavioral"):
        return analysis.intent
    return "coding" if analysis.requires_code and kind == "conceptual" else kind


def sql_definition(question):
    """Only exact bare definitions. Never swallow a follow-up or a query task."""
    if re.fullmatch(r"\s*(?:what is|what['’]s|define|explain)\s+s\s*q\s*l[\s?.!]*",
                    question, re.I):
        return """SQL stands for Structured Query Language.
It is a standardized, declarative programming language used to define database structures and to store, retrieve and manipulate data in relational database management systems (RDBMS) such as MySQL, PostgreSQL, Oracle Database and SQL Server.

SQL lets you specify the result you want while the database decides how to execute the query.

Working Mechanism

• Tables organize data into rows and columns.
• Primary keys identify rows, and foreign keys link related records.
• SQL lets you filter, sort, group and aggregate data.
• Transactions let you commit related changes together or roll them back.
• Constraints enforce rules that maintain data integrity.

```sql
SELECT name, salary
FROM employees
WHERE salary > 50000;
```"""
    return ""
