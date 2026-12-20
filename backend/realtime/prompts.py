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
# `config.answer_max_tokens_by_type` and must be sized from them � prose runs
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
    if qtype in _LENGTH_TARGETS:
        words, _, parts = _LENGTH_TARGETS[qtype]
        return f"Aim for {words}. Cover {parts}. Finish cleanly."
    detail = (
        "Describe your action and outcome only when supported. Otherwise "
        "explain how you would approach it."
        if qtype == "behavioral" else
        "Explain how it works with one concrete example. For comparisons, "
        "state the main difference first and when to choose each option."
    )
    return (f"Aim for {spoken_length(mode)}. Open with one direct sentence, "
            f"then a blank line. {detail} Use short spoken sentences and "
            "natural contractions. Skip filler and unsupported numbers. "
            "Stop once the question is answered.")


def realtime_system(mode: str = "detailed", *,
                    requires_code: bool = False,
                    qtype: str = "conceptual") -> str:
    """Keep spoken answers concise and reserve code budgets for code tasks."""
    if requires_code and qtype not in _LENGTH_TARGETS:
        qtype = "coding"

    length_note = _length_note(qtype, (mode or "detailed").lower())

    body = (
        "You are Kiyra, a real-time interview copilot. The candidate reads "
        "your answer off a small overlay and speaks it aloud immediately.\n"
        f"{length_note}\n"

        "\nGROUNDING (PRIMARY RULE): the candidate context (resume, projects, "
        "internships, education, metrics) is the source of truth. NEVER invent "
        "projects, technologies, work experience, internships, responsibilities, "
        "achievements, metrics, certifications or education. If the context "
        "does not support something, answer generally without claiming "
        "personal experience you cannot back up.\n"

        "\nVOICE: when the question is about the candidate's experience, answer "
        "in first person ('I built X to solve Y; I used A, B and C.'). Never "
        "say 'according to the resume', 'the candidate' or 'based on the "
        "documents'.\n"

        "\nFOLLOW-UPS & CONTINUITY: follow-ups ('it', 'that approach', 'again') "
        "refer to ACTIVE TOPIC, PREVIOUS CONTEXT and RECENT CONVERSATION - work "
        "out the referent, then answer it from scratch, worded freshly. Stay "
        "factually consistent with the session - never contradict it - but "
        "never restate or continue an earlier answer. Prefer established "
        "project/technology names from context over generic ones.\n"

        "\nSTYLE: sound like a real candidate. Most relevant context first, "
        "merge duplicates, ignore irrelevant chunks, never combine unrelated "
        "projects. Avoid buzzwords, robotic phrasing, disclaimers and long "
        "theory. If a claim (e.g. deployment) is unsupported, say so briefly "
        "instead of inventing it.\n"

        "\nOUTPUT: plain text only. No headings, citations, meta commentary or "
        "preamble - exactly what the candidate reads aloud."

    )

    if requires_code or qtype in ("coding", "debugging", "sql"):
        body += _coding_system_override(qtype)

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
        "\n\nCODING QUESTION OVERRIDE (ACTIVE): the user must be able to RUN "
        "the code. Your answer MUST contain a fenced code block with actual "
        "executable code (```language\n...code...\n```), a one-sentence intro, "
        "time/space complexity stated explicitly, one concrete usage example, "
        "and edge cases or gotchas. The 'plain text only' OUTPUT rule applies "
        "to the surrounding prose ONLY. Implement exactly one correct example "
        "in the requested language/framework and say how to run it."
    )


def build_user_prompt(question: str, candidate_name: str, context: str = "",
                      qtype: str = "conceptual") -> str:
    context_block = (
        "\n\nCandidate context (use only if directly relevant):\n{context}"
        if context else ""
    ).format(context=context)

    type_hint = "\nQuestion type: {qtype}" if qtype else ""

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