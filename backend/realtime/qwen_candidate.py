"""Compact instructions for independent technical questions on local Qwen."""
import os
import re
from realtime.interview_turn import personal
from realtime import core


def eligible(provider, question, analysis, resolution, qtype, mode):
    return (
        getattr(provider, "provider_label", "") == "ollama"
        and (core.active(provider) or getattr(provider, "model_name", "").lower() == "qwen3.5:4b")
        and mode == "auto" and not resolution.followup
        and not analysis.project_related and not personal(question)
        and qtype in {"conceptual", "coding", "debugging", "sql"}
        and not re.search(r"\b(my|our|your|resume|previously|experience|project|earlier|above)\b", question, re.I)
    )


def request(question, requires_code):
    if any(os.getenv(flag) == "1" for flag in ("KIYRA_V4", "KIYRA_V5", "KIYRA_V6")):
        return ("Answer this interview question accurately and completely. Be concise.",
                question, True, 0.2, 512)
    if os.getenv("KIYRA_V3") == "1":
        from realtime.grounding import guidance
        code = requires_code or bool(re.search(r"\b(write|implement|generate)\b", question, re.I))
        return guidance(question, code), question, True, 0.2, 512
    system = (
        "Answer the exact technical question directly. Cover each requested part in order. "
        "Use short paragraphs. Check any calculation, example and output before replying. "
        "State essential assumptions. Avoid personal claims and unsolicited tips."
    )
    if requires_code or re.search(r"\b(write|implement|code|generate)\b", question, re.I):
        system += (
            " For implementation requests give complete fenced code first. Use the supplied "
            "language, schema and constraints. Check edge cases and explain requested costs."
        )
    return system, question, True, 0.2, 512


def exact(question):
    """Only complete, unambiguous numeric tasks qualify for a direct answer."""
    if (core.profile() or os.getenv("KIYRA_V5") == "1" or os.getenv("KIYRA_V6") == "1"):
        from realtime.verified import solve
        verified = solve(question)
        if verified is not None:
            return verified
    elif os.getenv("KIYRA_V4") != "1":
        return None
    if len(question) > 240:
        return None
    from realtime.grounding import arithmetic
    result = arithmetic(question)
    if result is not None:
        return result

    # Require exactly three distinct labelled, non-negative counts.
    text = question.casefold().strip().rstrip("?.")
    request = r"(?:compute|calculate|find) (?:the )?precision and recall"
    match = re.fullmatch(rf"(?:for |given )?(.+?),? {request}", text)
    if not match:
        match = re.fullmatch(rf"{request} (?:for|given|with) (.+)", text)
    if not match:
        return None
    counts = {}
    for part in re.split(r",\s*(?:and )?| and ", match[1]):
        pair = re.fullmatch(r"(\d{1,9}) (true positives?|false positives?|false negatives?)", part)
        if not pair:
            return None
        key = pair[2].rstrip("s")
        if key in counts:
            return None
        counts[key] = int(pair[1])
    if len(counts) != 3:
        return None
    tp = counts["true positive"]

    def ratio(other):
        total = tp + counts[other]
        if not total:
            return "undefined (zero denominator)"
        return f"{tp}/{total} ({tp / total:.2%})"

    return f"Precision = {ratio('false positive')}\nRecall = {ratio('false negative')}"
