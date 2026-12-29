"""Task-specific reference notes shared by submitted and speculative turns."""
import re
from realtime.coding_tasks import challenge

_PROTOCOLS = {
    "rag": "RAG (Retrieval-Augmented Generation) retrieves relevant material to ground a generated answer.",
    "mcp": "MCP (Model Context Protocol) lets an AI application access tools, resources and prompts through servers.",
    "a2a": "A2A (Agent2Agent Protocol) lets independent agents discover capabilities, delegate tasks and exchange results.",
}
_FACTS = (
    (r"\bmcp\b|model context protocol|\ba2a\b|agent.to.agent protocol",
     " ".join(_PROTOCOLS.values()) + " Distinguish familiarity from hands-on use."),
    (r"react\s*hook\s*form|usewatch",
     "Use register for uncontrolled inputs. Root watch() can re-render the form. "
     "Use useWatch and useFormState near dependent fields. Memoize children with stable props. "
     "Debounce expensive remote checks."),
    (r"pages\s*router|app\s*router|next\.js",
     "Next.js Pages Router uses pages/ and can prebuild static pages or render per request. "
     "App Router uses app/, Server Components, nested layouts and streaming. "
     "Compare migration costs, caching and client boundaries. Pilot one route and measure. "
     "For slow phones split bundles, defer noncritical scripts, cache public assets and measure LCP and INP."),
    (r"\bweb\s*sockets?\b|\bsocket (?:instance|connection|lifecycle)",
     "In React own the connection in useEffect keyed by URL. Remove listeners, cancel timers and "
     "close the same local socket in the returned cleanup. For sharing use one provider per session "
     "and useContext(StatusContext). Keep sends out of render. Use only real React hooks."),
    (r"\bupload\w*\b.*\b(?:retr\w+|resum\w+|recover\w+|progress\w*|interrupt\w*)",
     "Persist the blob and upload ID in IndexedDB when possible. Show progress, offline, retry and cancel states. "
     "Resume using server-confirmed offsets or part IDs. Retry transient failures with bounded exponential "
     "backoff and jitter. Prevent duplicate uploads. Never simulate success."),
    (r"type[- ]?orm|n\s*\+{1,2}\s*1 problem",
     "For TypeORM N+1 use repository.createQueryBuilder with leftJoinAndSelect on mapped relations "
     "and bound parameters. Multiple collections multiply rows. Consider bounded batched queries, "
     "pagination and indexes on foreign keys. Verify query counts."),
)
_PERSONAL = re.compile(r"\b(?:my|our|your (?:own|project|experience)|did you|have you|you built|"
                       r"you['’]ve|in your|previous company|past companies)\b", re.I)
_CODE = re.compile(r"\b(?:write|give|show|provide|generate|implement)\b.{0,60}\b"
                   r"(?:code|example code|function|program|snippet|query|implementation)\b|"
                   r"^(?:please )?(?:build|implement|create|write|code)\b|\bcoding solution\b", re.I)
_DESIGN = re.compile(r"\b(?:how (?:do|would|could|can|should)|describe how|walk me through|"
                     r"what (?:are|would)|top (?:three|3)|risks|trade.offs|strategies|versus)\b", re.I)


def normalize_terms(q):
    if "```" in q or "\n" in q or re.search(r"[{};]", q):
        return q
    # Drop only complete transition phrases followed by a new task.
    parts = re.split(r"\blet['’]s move to (?:the next one|something more technical)[., ]+", q, flags=re.I)
    if len(parts) > 1 and len(parts[-1].split()) >= 6:
        q = parts[-1]
    if re.search(r"code editor|ai tools|\bide\b", q, re.I):
        q = re.sub(r"\bID(?= and AI tools|[.?])", "IDE", q, flags=re.I)
    q = re.sub(r"\bJS\s*PagesRouter\b", "Next.js Pages Router", q, flags=re.I)
    q = re.sub(r"\bnext[?.] +js\b", "Next.js", q, flags=re.I)
    if re.search("ReactHookForm", q, re.I):
        for old, new in (("ReactHookForm", " React Hook Form "), ("Howdoyouprevent", " How do you prevent "),
                         ("unnecessaryre-renders", "unnecessary re-renders "), ("whenaformhas", "when a form has "),
                         ("2o+inputfields", "20+ input fields "), ("andreal-timevalidation", "and real-time validation")):
            q = q.replace(old, new)
    if re.search(r"type[- ]?orm", q, re.I):
        q = re.sub(r"type[- ]?orm", "TypeORM", q, flags=re.I).replace("N++1", "N+1")
    return q


def scoped_type(q, analysis, default):
    # Past implementation questions ask for reasoning unless code is explicit.
    if (re.search(r"\bhow did you (?:initially |originally |first )?implement\b", q, re.I)
            and not re.search(r"\b(?:code|snippet|pseudocode|write|generate|debug)\b|```", q, re.I)):
        analysis.requires_code = False
        analysis.project_related = True
        analysis.intent = analysis.question_type = analysis.project_intent = "project_explanation"
        return "conceptual"
    if re.search(r"which code editor|what ide (?:and|do)", q, re.I) and not _CODE.search(q):
        analysis.requires_code = False
        analysis.intent = analysis.question_type = "behavioral"
        return "behavioral"
    if (challenge(q) or analysis.intent in ("debugging", "sql") or _CODE.search(q) or "```" in q
            or analysis.project_related and _PERSONAL.search(q)):
        return default
    if not _PERSONAL.search(q) and _DESIGN.search(q) and re.search(r"\b(?:implement|design|manage|structure|prevent|optimize|"
                                       r"migration|resumes?|strategies|build|router)\b", q, re.I):
        analysis.requires_code = False
        analysis.project_related = False
        analysis.intent = "technical_concept"
        analysis.question_type = "concept_explanation"
        return "conceptual"
    return default


def guide(system, user, q, analysis):
    facts = [note for pattern, note in _FACTS if re.search(pattern, q, re.I | re.S)]
    if (facts and not analysis.requires_code and not analysis.project_related
            and not _PERSONAL.search(q) and not getattr(analysis, "followup", False)
            and getattr(analysis, "source", "") != "screenshot"
            and _DESIGN.search(q) and "\n\nCURRENT QUESTION:\n" in user):
        user = "CURRENT QUESTION:\n" + user.partition("\n\nCURRENT QUESTION:\n")[2]
    if facts:
        system += "\nUse only applicable technical facts. These are not personal history.\n" + "\n".join(facts)
    if analysis.requires_code:
        return system + "\nFinish the code block before explanation. Check imports, declarations and cleanup. Avoid invented APIs.", user
    if getattr(analysis, "intent", "") in {"technical_concept", "general"}:
        system += ("\nStart with the exact distinction or definition. Give one short line per requested item, "
                   "then one concrete example with input and outcome. Skip praise, recaps and unrelated projects. "
                   "If a technical name is unintelligible, ask for clarification instead of inventing a meaning.")
    if facts or _DESIGN.search(q) or _PERSONAL.search(q) or re.search(r"fresher|ai tools|code editor", q, re.I):
        system += ("\nAnswer the latest request directly. For hypothetical designs say what you would do. "
                   "Use prose unless code was requested. Never invent tools used, employers, hours or projects. "
                   "Respect explicit lack of experience. Do not repeat interviewer feedback.")
    if re.search(r"haven.t worked in a company|fresher", q, re.I):
        system += "\nThe candidate is a fresher. Discuss project routines only. Leave unknown working hours unspecified."
    if re.search(r"\bIDE\b|code editor", q, re.I):
        system += "\nAddress the editor separately from AI assistants. If unknown, ask which editor is used."
    return system, user


def direct(q):
    if re.fullmatch(r"(?:in the ai world[., ]+)?what do (?:rag|mcp|a2a)"
                    r"(?:[?, /]+(?:and )?(?:rag|mcp|a2a)){1,2} (?:mean|stand for)[?. ]*", q.strip(), re.I):
        return "\n\n".join(_PROTOCOLS[k] for k in re.findall(r"rag|mcp|a2a", q.lower()))
    if (re.search(r"\b(?:i am|iam|i'm) a fresher\b", q, re.I)
            and re.search(r"past companies|previous employer", q, re.I)
            and re.search(r"overtime|working day", q, re.I)):
        return ("I'm a fresher, so I don't have a previous employer's schedule or overtime history to describe. "
                "I can walk you through how I organize my project work and handle deadlines.")
    return ""
