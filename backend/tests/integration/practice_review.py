"""Local oral practice. Only numeric self-assessments are kept in memory."""
from collections import defaultdict
from random import choice
from live_readiness import bank


def run(count=11, read=input):
    groups = defaultdict(list)
    for category, turns in bank():
        groups[category].append(turns)
    scores = defaultdict(list)
    missed = []
    for index in range(count):
        group = list(groups)[index % len(groups)]
        options = groups[group]
        turns = choice(options)
        for question in turns:
            print(f"\n{group}  •  {question}")
            read("Answer aloud and press Enter to review. ")
        print("Check correctness, a concrete example, and one limitation or trade-off.")
        score = read("Self-rating 0 missed, 1 partial, 2 clear, q finish > ").strip()
        while score not in {"0", "1", "2", "q"}:
            score = read("Choose 0, 1, 2 or q > ").strip()
        if score == "q":
            break
        scores[group].append(int(score))
        if score != "2":
            missed.append((int(score), turns))
    print("\nSelf-assessment by topic")
    for group, marks in scores.items():
        print(group, sum(marks), "/", 2 * len(marks))
    print("\nRevision queue")
    for _, turns in sorted(missed):
        print(" → ".join(turns))
    return scores


if __name__ == "__main__":
    run()
