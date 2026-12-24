"""Generated MCQs and fixed coding exercises with independent oracles."""
from dataclasses import dataclass
from random import Random
from collections import Counter


@dataclass
class Quiz:
    topic: str
    question: str
    options: list[int]
    answer: int
    explanation: str

    @property
    def letter(self):
        return "ABCD"[self.options.index(self.answer)]

    def prompt(self):
        return self.question + "\n" + "    ".join(
            f"{key}) {value}" for key, value in zip("ABCD", self.options))


def quizzes(seed, rounds):
    rng = Random(seed)
    for _ in range(rounds):
        p = rng.choice([5, 10, 15, 20, 25, 30, 35, 40, 45, 50])
        n = 20 * rng.randint(3, 40)
        hours, speed = rng.randint(2, 8), rng.randint(6, 24) * 5
        distance = hours * speed
        a, b, c = rng.sample(range(2, 55), 3)
        mean = a + b + c
        first, step, change = rng.randint(1, 20), rng.randint(2, 8), rng.randint(1, 6)
        seq = [first]
        for i in range(4):
            seq.append(seq[-1] + step + i * change)
        red, blue = rng.sample(range(2, 10), 2)
        units = rng.randint(3, 18)
        total = (red + blue) * units
        cost = 100 * rng.randint(2, 18)
        for topic, question, answer, why in [
            ("Percentage", f"What is {p}% of {n}?", n*p//100, f"{n} × {p} ÷ 100"),
            ("Speed", f"A train covers {distance} km in {hours} hours. Speed in km/h?",
             speed, f"{distance} ÷ {hours}"),
            ("Average", f"Mean of {3*a}, {3*b} and {3*c}?", mean, f"{3*mean} ÷ 3"),
            ("Series", f"Successive gaps increase by a fixed amount. Next after {seq[:4]}?",
             seq[4], f"The gaps grow by {change}. Add {step+3*change} to {seq[3]}"),
            ("Ratio", f"Red to blue is {red}:{blue}. Of {total} balls, how many are red?",
             red*units, f"{total} × {red} ÷ {red+blue}"),
            ("Profit", f"Cost is INR {cost}. Profit is {p}% of cost. Selling price in INR?",
             cost + cost*p//100, f"{cost} + {cost*p//100}"),
        ]:
            delta = max(1, answer // 10)
            offset = rng.randrange(4)
            choices = [answer + (j-offset)*delta for j in range(4)]
            rng.shuffle(choices)
            yield Quiz(topic, question, choices, answer, f"{why} = {answer}")


@dataclass
class Task:
    title: str
    solution: str
    complexity: str
    cases: list


def problems(seed):
    rng = Random(seed)
    strings = ["", "a", "ab", "abba", "A a", "aabb", "aßb", "1221"]
    arrays = [[], [0], [-1], [3, 3], [-5, 4, -5], [1, 2, 3], [2, 0, -2]]
    for _ in range(20):
        strings.append("".join(rng.choices("ABCba ", k=rng.randint(1, 18))))
        arrays.append([rng.randint(-15, 15) for _ in range(rng.randint(1, 20))])
    for title, data, oracle, body, cost in [
        ("Reverse a string", strings, lambda x: "".join(reversed(x)), "return x[::-1]",
         "O(n) time, O(n) output"),
        ("Is the exact string a palindrome? Return bool", strings,
         lambda x: all(x[i] == x[-1-i] for i in range(len(x)//2)), "return x == x[::-1]",
         "O(n) time and O(n) temporary space"),
        ("Count distinct integers in a list", arrays, lambda x: len(Counter(x)),
         "return len(set(x))", "Expected O(n) time, O(k) space for k unique values"),
        ("Sum all even integers in a list", arrays, lambda x: sum(n for n in x if not n % 2),
         "s = 0\n    for n in x:\n        if n % 2 == 0:\n            s += n\n    return s",
         "O(n) time, O(1) extra space for bounded integers"),
        ("Return the second largest distinct integer or None", arrays,
         lambda x: max((n for n in x if n != max(x)), default=None),
         "a = sorted(set(x))\n    return a[-2] if len(a) >= 2 else None",
         "Expected O(n + k log k) time and O(k) space for k distinct values"),
        ("Return a sorted list of unique integers", arrays, lambda x: sorted(Counter(x)),
         "return sorted(set(x))", "Expected O(n + k log k) time, O(k) space"),
    ]:
        yield Task(title, "def solve(x):\n    " + body, cost, [(x, oracle(x)) for x in data])
