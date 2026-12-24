# Kiyra practice lab

Run these from the backend directory with Python 3.11 or later. No third-party packages, OTP, desktop session, or backend server are needed.

~~~powershell
python -m practice aptitude --count 12
python -m practice coding
python -m practice all --model --seed 42
~~~

The first command gives you an interactive quiz. Enter A, B, C or D. Each question has one computed answer and four distinct options. Categories rotate through percentages, speed, averages, fixed second differences, ratios and profit.

For coding, paste a Python function with its indentation, then enter END on its own line.

~~~python
def solve(x):
    return x[::-1]
END
~~~

The example solves the first exercise. The remaining exercises cover palindromes, distinct counts, even sums, second largest distinct values and sorted unique values. Inputs include empty sequences, duplicates and seeded random examples.

The bounded interpreter walks Python syntax trees. It supports simple assignments, for loops, if, return, indexing, slices, comparisons, addition, subtraction, floor division, modulo membership, single-loop list comprehensions, append, add, reverse, sort and selected built-ins. Unsupported syntax can fail even for valid Python. Use only simple def solve(x) functions. Code is checked against examples, which cannot prove general correctness. Complexity notes describe the reference solutions only.

With --model, leave the local Bonsai server running on 127.0.0.1 port 8080. Only generated practice material goes to that endpoint. This measures direct model replies independently of Kiyra's overlay, microphone, OCR and retrieval system. MCQs accept a letter, a matching letter and value, a standalone numeric answer or an explicit final answer line. Conflicts and unrecognized formats are reported as unclear. The denominator includes every question. The model gets one repair attempt per failed coding task. Compare first attempts separately from repairs. Use the same seed across runs to repeat the questions and cases.
