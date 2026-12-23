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
        self.lock = threading.Lock()
        self.rows = deque(maxlen=5000)
        self.enabled = False
        self.window = None
        self.reset()

    def reset(self):
        self.last_frame = None
        self.stt = False
        self.pending = self.turn = None
        self.result = "No verified audio answer yet"

    def observe(self, kind, data):
        if kind == "transcript.segment":
            body = " ".join((data.get("text") or "").split())
            if not body or data.get("duplicate") or data.get("source") == "typed":
                return
            with self.lock:
                if self.enabled:
                    self.rows.append((datetime.now().strftime("%H:%M:%S"), body))
            self.stt = True
            self.turn = " ".join((data.get("current") or body).split()).casefold()
        elif kind == "answer.generating":
            question = " ".join((data.get("question") or "").split()).casefold()
            self.pending = data.get("request_id") if (
                data.get("source") == "send" and self.turn == question) else None
            self.turn = None
        elif kind == "answer.generated" and self.pending and data.get("request_id") == self.pending:
            self.pending = None
            if (data.get("answer") or "").strip():
                self.result = ("Audio answer received · server %s ms · RAG %s · warnings %s"
                               % (data.get("latency_ms", "?"), data.get("rag", "?"),
                                  len(data.get("quality_warnings") or [])))
        elif kind in {"answer.cancelled", "error", "turn.cleared"}:
            self.pending = self.turn = None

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
        status = ttk.Label(box, justify="left")
        status.pack(anchor="w")
        ttk.Label(box, text="Play a test question through system audio, then press Send in Kiyra.").pack(anchor="w")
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

        def poll():
            last = self.last_frame
            audio = last is not None and time.monotonic() - last < 3
            status.configure(text=(
                f"Connection {'up' if app.ws_connected else 'down'}   ·   "
                f"Recent frames {'yes' if audio else 'no'}   ·   Dropped {app._ws_audio_dropped}\n"
                f"Speech recognized {'yes' if self.stt else 'no'}   ·   Notes {len(self.rows)} segments\n"
                + self.result))
            win.after(750, poll)

        win.protocol("WM_DELETE_WINDOW", close)
        refresh()
        poll()
