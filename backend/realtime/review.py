"""Local reference search, request planning and optional bounded draft review."""
import os
import inspect
from realtime import evidence
import re


def search(text):
    return evidence.rank(text)


def parts(question):
    chunks = re.split(r"(?<=[?.!])\s+|,\s+(?=(?:then |and )?(?:explain|show|list|compare|give|return|include)\b)|"
                      r"\s+and\s+(?=explain|show|list|compare|give|return|include)", question[:2400], flags=re.I)
    return [s.strip() for s in chunks if s.strip()][:6]


def plan(question):
    requests = parts(question)
    if len(requests) < 2:
        return ""
    labels = []
    for part in requests:
        kind = next((label for keyword, label in (
            ("compare|difference|contrast", "distinction"),
            ("complexity|space cost", "cost"),
            ("example|illustrate", "example"),
            ("fail|error|reject", "failure path"),
            ("implement|write|code", "implementation"),
            ("why|explain", "reasoning"),
        ) if re.search(keyword, part, re.I)), "main point")
        labels.append(kind)
    return ("\nCover the requested parts in order where relevant (" +
            ", ".join(labels) + "). Preserve constraints. Do not print a checklist.")


def enabled(code=False):
    mode = os.getenv("KIYRA_REVIEW", "0")
    return mode == "1" or (mode == "code" and code)


async def reviewed(provider, messages, options, assess, report):
    """Buffer only in opt-in mode. Never show a draft known to fail checks."""
    current = messages
    for attempt in range(2):
        report["attempts"] = attempt + 1
        stream = await provider.complete(current, **options)
        draft = "".join([piece async for piece in stream]).strip()
        result = assess(draft)
        issues = list(await result if inspect.isawaitable(result) else result)
        if not draft:
            issues.append("Empty draft")
        if getattr(provider, "last_done_reason", None) == "length":
            issues.append("Truncated answer")
        report.setdefault("checks", []).append(issues)
        if not issues:
            yield draft
            return
        if attempt:
            from ai.provider import AIProviderError
            raise AIProviderError("Draft still failed checks: " + ", ".join(issues)[:240])
        # Never promote generated text or user input into the system role.
        current = [dict(messages[0], content=messages[0]["content"] +
                        "\nRegenerate from scratch. Address these check failures: " +
                        ", ".join(issues)[:360] + ". Give one concise complete answer."),
                   *messages[1:]]
        options = dict(options, temperature=0.0)
