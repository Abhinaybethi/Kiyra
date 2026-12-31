"""Report actual routing without logging candidate text or prompts."""
import os
import re
from contextvars import ContextVar

# Set only by the isolated regression runner, never by websocket input.
audit = ContextVar("answer_audit", default=None)
LITERAL = re.compile(r"""(?<!\w)'[^'\n]*'|"[^"\n]*"|`[^`\n]*`|!==|===|=>|>=|<=|!=|==|\?\?|&&|\|\||\b\w+\.\w+\b""")


def describe(provider, original, normalized, focused, resolved, prompt,
             *, direct, compact, exact=False, speculative=False):
    profiles = [f"v{i}" for i in range(6, 2, -1) if os.getenv(f"KIYRA_V{i}") == "1"]
    route = "computed" if exact else "reference" if direct else "compact" if compact else "context"
    info = dict(profile=profiles[0] if profiles else "default", route=route,
                provider=str(getattr(provider, "provider_label", "unknown")),
                model=str(getattr(provider, "model_name", "unknown")),
                speculative=speculative)
    if not direct:
        info["original_present"] = original in prompt
        info["missing_literals"] = sum(value not in prompt for value in set(LITERAL.findall(original)))
    trace = audit.get()
    if trace is not None:
        trace.update(original=original, normalized=normalized, focused=focused, resolved=resolved,
                     final_input=None if direct else prompt, runtime=info)
    return info


def preserve(original, candidate):
    """Reject edits that drop or change quoted strings, operators or dotted names."""
    if candidate == original:
        return candidate
    before = LITERAL.findall(original)
    return original if before and before != LITERAL.findall(candidate) else candidate
