"""Opt-in project snapshots from public Abhinaybethi repository READMEs.
Kiyra details are from backend/realtime/session.py and desktop/audio_loopback.py.
Only the selected records are eligible for the current connection.
"""
import re

PROJECTS = {
    "expense": ("Expense Tracker", r"expense[ -]?(?:tracker|app|manager)|sharpner-tasks",
        "sharpner-tasks/master", "Daily expense management with vanilla JavaScript, Node.js, Express, Sequelize and MySQL. "
        "JWT in an HttpOnly cookie plus CSRF protection. Expense queries enforce ownership in the database. "
        "For example, an edit must match both the expense and authenticated owner. "
        "Cashfree Sandbox premium membership requires server-side payment verification. "
        "Local INT8 MiniLM through Transformers.js supports categorization and smart entry."),
    "chat": ("Cove Group Chat", r"cove(?: chat)?|group[ -]?chat|chat app(?:lication)?",
        "group-chat/main", "Real-time messaging with vanilla JavaScript, Node.js, Express, Socket.IO and SQLite. "
        "scrypt password hashes, HttpOnly session cookies and hashed session tokens in SQLite. "
        "Direct messages, private groups, typing indicators and read receipts. "
        "Private uploads use 15-minute signed URLs, with S3 or private local storage. "
        "Gemini writing suggestions are optional and require consent."),
    "friday": ("F.R.I.D.A.Y.", r"f\.?r\.?i\.?d\.?a\.?y|friday assistant",
        "F.R.I.D.A.Y/main", "Windows voice assistant. Silero VAD detects speech, faster-whisper transcribes, "
        "and deterministic routing handles recognized intents. Local LLM reasoning, hybrid knowledge retrieval, "
        "contextual memory and tool execution support other requests. Web research is opt-in. Kokoro ONNX speaks responses."),
    "kiyra": ("Kiyra", r"kiyra|k[iy]ara assistant",
        "Kiyra/improve/session-readiness", "Desktop interview and meeting assistant. Tkinter captures system audio "
        "via WASAPI loopback and sends 16 kHz mono frames over WebSocket to FastAPI. "
        "Separate Whisper preview and final paths keep provisional text out of submitted questions. "
        "Explicit Send triggers answer streaming with session memory and relevant retrieved evidence."),
    "clips": ("Clips-Cuts", r"clips?[ -]?(?:cuts|cutting)|(?:ai )?(?:youtube )?shorts generator",
        "clips-cutting/main", "Local video-to-shorts pipeline. Extract 16 kHz audio, transcribe with faster-whisper, "
        "rank candidates using signals including motion and audio activity, then cut with FFmpeg, "
        "reframe vertically to 1080x1920 and add styled ASS captions.")
}


def selected(values):
    if not isinstance(values, (list, tuple)):
        return ()
    return tuple(key for key in PROJECTS if key in values)


def matches(text):
    return [key for key, (_, pattern, _, _) in PROJECTS.items()
            if re.search(r"\b(?:" + pattern + r")\b", text, re.I)
            and not (key == "friday" and re.search(r"\b(on|last|next|this|by) friday\b", text, re.I))]


def evidence(values, question, turns=(), followup=False):
    keys = selected(values)
    if not keys:
        return ""
    hits = matches(question)
    if not hits and re.search(r"\b(?:my|your|the|list|which|what|these|all) (?:resume )?projects\b", question, re.I):
        return "Selected project overview:\n" + "\n".join(
            PROJECTS[k][0] + " — " + PROJECTS[k][3].split(". ")[0] for k in keys)
    linked = re.search(r"\b(it|its|there|that project|this project|did you|you implement|you handle)\b", question, re.I)
    if not hits and (followup or linked):
        for turn in reversed(turns[-4:]):
            previous = matches(turn.question)
            if previous:
                if len(previous) == 1:
                    hits = previous
                break
            if not turn.followup:
                break
    if not hits and re.search(r"\b(?:your|my|the) (?:main )?project\b", question, re.I):
        if len(keys) != 1:
            return "Project unspecified. Ask which project: " + ", ".join(PROJECTS[k][0] for k in keys)
        hits = list(keys)
    if not hits or any(key not in keys for key in hits):
        return ""
    return "Selected repository facts. Keep projects separate. Describe implementation directly. " \
           "Do not infer personal contributions, challenges, production usage or metrics.\n" + "\n".join(
               f"{PROJECTS[k][0]} ({PROJECTS[k][2]}): {PROJECTS[k][3]}" for k in hits)
