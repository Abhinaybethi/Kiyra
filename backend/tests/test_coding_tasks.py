import re
import shutil
import subprocess

import pytest

from realtime.coding_tasks import reference
from realtime.interview_turn import focus, task_prompt
from realtime.question_analyzer import analyze_question


def test_custom_cases():
    for q in ("Solve LeetCode 206 in Python", "LeetCode 1 Two Sum in TypeScript",
              "Given an array of integers, return the largest product",
              "LeetCode 1 Two Sum without a hash map"):
        a = analyze_question(q)
        assert a.requires_code and not reference(q)
        assert "signature" in task_prompt("", q, q, a)[0]
    for q in ("Explain Two Sum", "LeetCode 20 hints only", "LeetCode 1 Two Sum II"):
        assert not reference(q)


def test_server():
    q = focus("write a code for connecting express and nodejs")
    assert analyze_question(q).requires_code
    assert "app.listen(3000" in reference(q)
    assert not reference(q + " on port 9000")


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js required")
def test_execute_reference_answers():
    scripts = []
    for q in ("LeetCode 1 Two Sum", "Solve LeetCode 20", "Reverse linked list in JavaScript"):
        assert analyze_question(q).requires_code
        scripts.append(re.search(r"```javascript\n(.*?)\n```", reference(q), re.S)[1])
    scripts.append("""
const assert = require('node:assert/strict');
assert.deepEqual(twoSum([3,3],6), [0,1]);
assert.deepEqual(twoSum([-2,8,5],3), [0,2]);
assert.deepEqual(twoSum([1],2), []);
assert.equal(isValid('([]){}'), true);
for (const s of ['([)]',']','((']) assert.equal(isValid(s), false);
assert.equal(reverseList(null), null);
const b = {val:2,next:null}, a = {val:1,next:b};
assert.equal(reverseList(a), b);
assert.equal(b.next, a);
assert.equal(a.next, null);
""")
    subprocess.run(["node", "-e", "\n".join(scripts)], check=True, timeout=5)
