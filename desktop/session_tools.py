"""Session-local meeting notes and evidence from actual WebSocket events."""
from collections import deque
from datetime import datetime
import re
import threading
import time

CUES = {
    "Possible decisions": r"\b(agreed to|we decided|we chose|approved|let's go with)\b",
    "Possible actions": r"\b(i'll|we'll|i will|we will|please|assigned to|needs? to|action item)\b",
    "Timing": r"\b(due|deadline|tomorrow|today|by (?:next|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
    "Questions to review": r"\?|^(?:how|why|when|who|what|can|could|should)\b",
}


def minutes(rows):
    lines = ["# Meeting notes", "", "System audio only. Verify suggestions against the transcript."]
    for title, pattern in CUES.items():
        matches = [row for row in rows if re.search(pattern, row[1], re.I)]
        if matches:
            lines.extend(["", "## " + title])
            lines.extend(f"- {stamp}  {body}" for stamp, body in matches)
    lines.extend(["", "## Transcript"])
    lines.extend(f"- {stamp}  {body}" for stamp, body in rows)
    return "\n".join(lines)


class SessionTools:
    def __init__(self):
        self.lock = threading.RLock()
        self.rows = deque(maxlen=5000)
        self.enabled = False
        self.window = None
        self.reset()

    def reset(self):
        with self.lock:
            return self._reset()

    def _reset(self):
        self.last_frame = None
        self.stt = False
        self.clean = 0
        self.last_answer = self.started = self.first = None
        self.sent_at = None
        self.active_turn = self.submitted = None
        self.pending = self.turn = None
        self.result = "No verified audio answer yet"

    def observe(self, kind, data):
        with self.lock:
            return self._observe(kind, data)

    def _observe(self, kind, data):
        now = time.monotonic()
        if kind == "local.send":
            self.sent_at = now
        elif kind == "turn.submitted" and data.get("next_turn_id"):
            self.submitted, self.turn = self.turn, None
            self.active_turn = data["next_turn_id"]
        elif kind == "listening.started":
            if data.get("turn_id") != self.active_turn:
                self.active_turn = data.get("turn_id")
                self.turn = None
        elif kind == "transcript.segment":
            if self.active_turn and data.get("turn_id") not in (None, "", self.active_turn):
                return
            if data.get("source") == "typed":
                self.turn = None
                return
            body = " ".join((data.get("text") or "").split())
            if not body or data.get("duplicate"):
                return
            if self.enabled:
                self.rows.append((datetime.now().strftime("%H:%M:%S"), body))
            self.stt = True
            self.turn = " ".join((data.get("current") or body).split()).casefold()
        elif kind == "answer.generating":
            question = " ".join((data.get("question") or "").split()).casefold()
            if self.pending:
                self.clean = 0
            self.pending = data.get("request_id") if (
                data.get("source") == "send" and (self.submitted or self.turn) == question) else None
            if self.submitted is None and data.get("source") == "send":
                self.turn = None
            self.submitted = None
            self.first = None
            self.started = (self.sent_at if self.sent_at is not None else now) if self.pending else None
            self.sent_at = None
            if self.pending:
                self.result = "No verified audio answer yet. Waiting for response."
        elif kind in {"answer.streamed", "answer.generated"}:
            if not self.pending or data.get("request_id") != self.pending:
                return
            if kind == "answer.streamed":
                if self.first is None and (data.get("delta") or "").strip():
                    self.first = now - self.started
                return
            self.pending = None
            warnings = list(data.get("quality_warnings") or [])
            if not (data.get("answer") or "").strip():
                self.clean = 0
                self.result = "Empty answer. Check the model."
                return
            if self.first is None:
                warnings.append("no stream")
            elif self.first > 2:
                warnings.append("slow first chunk")
            if now - self.started > 10:
                warnings.append("slow completion")
            if self.last_frame is None or now - self.last_frame > 15:
                warnings.append("no recent frames")
            if self.last_answer is None or now - self.last_answer > 180:
                self.clean = 0
            self.clean = 0 if warnings else self.clean + 1
            self.last_answer = now
            first = "unknown" if self.first is None else f"{self.first:.2f}s"
            self.result = (f"Audio answer received · first chunk {first} · "
                           f"total {now-self.started:.2f}s · RAG {data.get('rag', '?')}\n"
                           + (", ".join(map(str, warnings)) if warnings else "No warnings"))
        elif kind in {"answer.cancelled", "error", "session.error", "turn.cleared"}:
            if data.get("request_id") and data["request_id"] != self.pending:
                return
            self.pending = self.turn = self.sent_at = None
            self.clean = 0
            self.result = "Check interrupted. Try another audio question."

    def summary(self, connected, drops):
        with self.lock:
            return self._summary(connected, drops)

    def _summary(self, connected, drops):
        now = time.monotonic()
        if not connected:
            return "Disconnected. Wait for reconnection."
        if self.sent_at is not None:
            return "Waiting for generation" if now-self.sent_at < 15 else "No generation event. Check the backend."
        if self.pending:
            if now - self.started > 15:
                return "No completion after 15 seconds. Check the model."
            return "Waiting for the current answer"
        if self.last_answer is not None and now - self.last_answer > 180:
            return "Last check expired. Test again."
        if drops:
            return "Audio frames dropped. Check performance and retry."
        if self.last_frame is None or now - self.last_frame > 15:
            return "Play a question to verify recent system audio."
        if self.clean >= 3:
            return "Three audio turns passed timing checks. Review accuracy separately."
        return f"Consecutive audio turns within limits: {self.clean}/3"

    def open(self, app):
        import tkinter as tk
        from tkinter import filedialog, messagebox, scrolledtext, ttk
        if self.window and self.window.winfo_exists():
            self.window.lift()
            return
        win = self.window = tk.Toplevel(app.root)
        win.title("Kiyra | Session check and meeting notes")
        box = ttk.Frame(win, padding=14)
        box.pack(expand=True, fill="both")
        status = ttk.Label(box, justify="left", wraplength=600)
        status.pack(anchor="w")
        ttk.Label(box, text="Play three test questions through system audio. Press Send after each transcript.").pack(anchor="w")
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=10)
        view = scrolledtext.ScrolledText(box, width=80, height=19, wrap="word")
        view.pack(fill="both", expand=True)

        def snapshot():
            with self.lock:
                return list(self.rows)

        def refresh():
            view.configure(state="normal")
            view.delete("1.0", "end")
            view.insert("end", minutes(snapshot()))
            view.configure(state="disabled")

        def toggle():
            if not self.enabled and not messagebox.askyesno(
                    "Participant consent", "Do all participants agree to transcription and notes? "
                    "The panel keeps the latest 5,000 segments. Backend session storage is separate.",
                    parent=win):
                return
            with self.lock:
                self.enabled = not self.enabled
            switch.configure(text="Pause notes" if self.enabled else "Start notes")
            refresh()

        def export():
            path = filedialog.asksaveasfilename(parent=win, defaultextension=".md")
            if path:
                try:
                    with open(path, "w", encoding="utf-8") as file:
                        file.write(minutes(snapshot()))
                except OSError as err:
                    messagebox.showerror("Save failed", str(err), parent=win)

        def clear():
            if messagebox.askyesno("Clear notes", "Erase this panel's notes?", parent=win):
                with self.lock:
                    self.rows.clear()
                refresh()

        def close():
            with self.lock:
                self.enabled = False
            win.destroy()

        switch = ttk.Button(bar, text="Start notes", command=toggle)
        switch.pack(side="left")
        for label, action in (("Refresh", refresh), ("Export Markdown", export), ("Clear", clear)):
            ttk.Button(bar, text=label, command=action).pack(side="left", padx=3)

        baseline = app._ws_audio_dropped

        def restart():
            nonlocal baseline
            baseline = app._ws_audio_dropped
            self.reset()

        ttk.Button(bar, text="Retest", command=restart).pack(side="left", padx=3)

        def poll():
            last = self.last_frame
            audio = last is not None and time.monotonic() - last < 3
            status.configure(text=(
                f"Connection {'up' if app.ws_connected else 'down'}   ·   "
                f"Recent frames {'yes' if audio else 'no'}   ·   Dropped {app._ws_audio_dropped}\n"
                f"Speech recognized {'yes' if self.stt else 'no'}   ·   Notes {len(self.rows)} segments\n"
                + self.result + "\n" + self.summary(app.ws_connected, app._ws_audio_dropped - baseline)))
            win.after(750, poll)

        win.protocol("WM_DELETE_WINDOW", close)
        refresh()
        poll()
