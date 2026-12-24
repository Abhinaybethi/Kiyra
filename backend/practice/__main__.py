"""Run with python -m practice from backend."""
import argparse
import json
from .grading import parse_choice
import secrets
import urllib.request
from itertools import islice
from .checker import check
from .drills import quizzes, problems


def bonsai(prompt):
    payload = dict(model="bonsai-8b", messages=[dict(role="user", content=prompt)],
                   max_tokens=350, temperature=0, stream=False)
    req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read(65536))["choices"][0]["message"]["content"].strip()


def read_code():
    print("Enter def solve(x) and its body. Finish with a line containing END.")
    lines = []
    while (line := input()) != "END":
        lines.append(line)
    return "\n".join(lines)


def drill(mode, seed, count, ask=None):
    scores = {}
    if mode in ("all", "aptitude"):
        correct = unclear = 0
        for item in islice(quizzes(seed, (count+5)//6), count):
            print("\n" + item.prompt())
            if ask:
                reply = ask(item.prompt() + "\nRespond with just one letter A, B, C or D.")
                print("Model ending:", repr(reply[-180:]))
            else:
                reply = input("Your choice > ")
            choice = parse_choice(reply, item.options)
            correct += choice == item.letter
            unclear += choice is None
            status = "Unclear" if choice is None else ("Correct" if choice == item.letter else "Wrong")
            print(status, choice or "-", "| Expected", item.letter, item.explanation)
        print("Aptitude breakdown:", correct, "correct,", count-correct-unclear, "wrong,", unclear, "unclear")
        scores["Aptitude"] = (correct, count)
    if mode in ("all", "coding"):
        correct = repaired = unchecked = 0
        tasks = list(problems(seed))
        for task in tasks:
            print("\n" + task.title)
            prompt = (task.title + ". Write only Python def solve(x): without annotations. "
                      "Use simple assignment, for, if, comparisons, slices, +, -, %, +=, "
                      "sum, set, sorted, len, range, list, reversed. No imports. For strings prefer slicing.")
            for attempt in range(2):
                source = ask(prompt) if ask else read_code()
                ok, reason = check(source, task.cases)
                print(reason)
                if not ok and attempt == 0 and not reason.startswith("x="):
                    unchecked += 1
                if not ok and ask:
                    print("Model code:", repr(source[:1500]))
                if ok:
                    correct += attempt == 0
                    repaired += attempt == 1
                    break
                if attempt == 0:
                    if not ask and input("Try again? [y/N] ").lower() != "y":
                        break
                    prompt += f"\nPrevious attempt:\n{source[:1500]}\nCheck failed: {reason}. Revise."
            print("Reference solution\n" + task.solution + "\n" + task.complexity)
        scores["Coding first attempt"] = (correct, len(tasks))
        print("Coding first attempt:", correct, "passed,", len(tasks)-correct-unchecked,
              "output mismatches,", unchecked, "unverified")
        print("Additional tasks passed on retry:", repaired)
    for topic, (passed, total) in scores.items():
        print(f"{topic}   {passed}/{total}")
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["all", "coding", "aptitude"], nargs="?", default="all")
    parser.add_argument("--model", action="store_true", help="Benchmark local Bonsai instead of yourself")
    parser.add_argument("--count", type=int, default=6, help="Number of aptitude questions")
    parser.add_argument("--seed", type=int, default=secrets.randbits(32))
    args = parser.parse_args()
    if not 1 <= args.count <= 600:
        parser.error("Choose 1 to 600 questions")
    print("Practice seed", args.seed)
    try:
        drill(args.mode, args.seed, args.count, bonsai if args.model else None)
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError) as error:
        raise SystemExit(f"Practice interrupted ({type(error).__name__}). Check local Bonsai on port 8080 or omit --model.")
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("Practice stopped.")
