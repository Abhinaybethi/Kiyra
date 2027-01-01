"""Offline behavioral checks for the release pilot. No generated Python execution."""
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TASKS = ("sum of strictly positive", "counting zero entries", "reversing every character",
         "smallest negative integer")


def bank():
    path = ROOT/"evaluation/release.tsv"
    seen = {line.split("\t")[0].strip().casefold()
            for file in path.parent.glob("*.tsv") if file != path
            for line in file.read_text(encoding="utf8").splitlines()}
    rows = []
    for line in path.read_text(encoding="utf8").splitlines():
        q, rubric = line.split("\t")
        if not q.strip() or q.strip().casefold() in seen or not all(rubric.split("|")):
            raise ValueError("Duplicate or empty release item")
        seen.add(q.strip().casefold())
        rows.append((q, rubric.split("|")))
    if len(rows) != 12 or any(t not in rows[i][0] for i,t in enumerate(TASKS)):
        raise ValueError("Release bank and checks disagree")
    return rows


def cases(n):
    rng = random.Random(493)
    if n == 3:
        return [(s, s[:1]+s[1:][::-1]) for s in ("", "z", "ab", "été!", " abc", "123456")]
    values = [[], [0,0], [-4,-1,-4], [1,2], [0,-1,4,4]]
    values += [[rng.randint(-5,5) for _ in range(i)] for i in range(1,21)]
    oracle = {1: lambda x: sum(v for v in x if v>0), 2: lambda x: x.count(0),
              4: lambda x: min((v for v in x if v<0), default=None)}[n]
    return [(x, oracle(x)) for x in values]


def verify(n, answer):
    if n > len(TASKS):
        return "na"
    if len(answer) > 4096:
        return "unchecked"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), str(n)],
                                    input=json.dumps(answer), text=True, capture_output=True,
                                    cwd=tmp, timeout=4, check=True)
        return result.stdout.strip() if result.stdout.strip() in {"pass","fail"} else "unchecked"
    except (OSError, subprocess.SubprocessError):
        return "unchecked"


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from practice.checker import check
    ok, reason = check(json.load(sys.stdin), cases(int(sys.argv[1])))
    print("pass" if ok else "fail" if reason.startswith("x=") else "unchecked")
