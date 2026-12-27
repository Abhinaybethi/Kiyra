"""Choose one local interview and export its Q&A for review."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def export(database, folder):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        sessions = db.execute("""
            SELECT session_id, datetime(min(answered_at), '+330 minutes'), count(*),
                   min(id), max(id)
            FROM session_turns GROUP BY session_id ORDER BY max(id) DESC LIMIT 20
        """).fetchall()
        if not sessions:
            raise SystemExit("No saved turns.")
        print("ID | Start (IST) | Turns | First question")
        for sid, start, count, first, _ in sessions:
            q = db.execute("SELECT question FROM session_turns WHERE id=?", (first,)).fetchone()[0]
            print(sid, start, count, " ".join((q or "").split())[:90], sep=" | ")
        sid = input("Session ID to export: ").strip()
        if not sid.isdecimal():
            raise SystemExit("Enter a numeric session ID.")
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute("""
            SELECT session_id, datetime(answered_at,'+330 minutes') AS time_ist,
                   question, answer, resolved_question, topic, follow_up
            FROM session_turns WHERE session_id=? ORDER BY id
        """, (int(sid),))]
    if not rows:
        raise SystemExit("No turns for that ID.")
    target = folder / f"Kiyra_{sid}_{len(rows)}_turns.json"
    with target.open("x", encoding="utf-8") as out:
        json.dump(rows, out, indent=2, ensure_ascii=False)
    print("Saved", target)


if __name__ == "__main__":
    export(Path(__file__).resolve().parents[1] / "data/interview_platform.db", Path.home())
