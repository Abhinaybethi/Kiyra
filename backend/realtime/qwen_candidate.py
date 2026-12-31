"""Compact instructions for independent technical questions on local Qwen."""
import os
import re
from realtime.interview_turn import personal


def eligible(provider, question, analysis, resolution, qtype, mode):
    return (
        getattr(provider, "provider_label", "") == "ollama"
        and getattr(provider, "model_name", "").lower() == "qwen3.5:4b"
        and mode == "auto" and not resolution.followup
        and not analysis.project_related and not personal(question)
        and qtype in {"conceptual", "coding", "debugging", "sql"}
        and not re.search(r"\b(my|our|your|resume|previously|experience|project|earlier|above)\b", question, re.I)
    )


def request(question, requires_code):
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
