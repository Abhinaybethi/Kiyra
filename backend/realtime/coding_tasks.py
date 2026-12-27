"""Narrow reference solutions and routing for free-form programming problems."""
import re


def challenge(text):
    q = text.lower().strip()
    if re.match(r"(?:what (?:is|are)|why|explain|describe|give me a hint|how (?:does|do))\b", q):
        return False
    if re.search(r"\b(?:hint[s]? only|no code|without code|do not solve)\b", q):
        return False
    return bool(re.search(
        r"^(?:(?:please )?(?:solve|implement|code|write (?:a )?code for)\s+)?"
        r"(?:leet\s*code\s*(?:#?\d+|[:.-]?\s+\w+)|two sum|valid parentheses|reverse linked list)\b"
        r"|\bgiven\b[\s\S]{0,400}\b(?:array|integers?|string|linked list|tree|matrix|graph|nums|head)\b"
        r"[\s\S]{0,500}\b(?:return|find|compute|determine)\b", q))


_EXPRESS = """Express runs inside Node.js. Save this as server.cjs after running npm install express.

```javascript
const express = require('express');
const app = express();

app.get('/', (req, res) => {
  res.send('Hello from Express!');
});

app.listen(3000, () => console.log('http://localhost:3000'));
```

Run node server.cjs and open http://localhost:3000/ in a browser.
GET / returns HTTP 200 with Hello from Express!"""

_CASES = {
    "1": ("two sum", "twoSum",
          "Store earlier indices in a map. Check the complement before inserting to avoid reusing an index.",
          """function twoSum(nums, target) {
  const seen = new Map();
  for (let i = 0; i < nums.length; i++) {
    const need = target - nums[i];
    if (seen.has(need)) return [seen.get(need), i];
    seen.set(nums[i], i);
  }
  return [];
}""", "[3, 3], target 6 returns [0, 1].", "O(n) expected time and O(n) extra space."),
    "20": ("valid parentheses", "isValid",
           "Push expected closing brackets onto a stack and match each closer against the top.",
           """function isValid(s) {
  const pairs = { '(': ')', '[': ']', '{': '}' };
  const stack = [];
  for (const ch of s) {
    if (pairs[ch]) stack.push(pairs[ch]);
    else if (stack.pop() !== ch) return false;
  }
  return stack.length === 0;
}""", "([]) returns true. ([)] returns false.", "O(n) time and O(n) extra space."),
    "206": ("reverse linked list", "reverseList",
            "Save the next node before reversing each link. Return the new head.",
            """function reverseList(head) {
  let prev = null;
  while (head) {
    const next = head.next;
    head.next = prev;
    prev = head;
    head = next;
  }
  return prev;
}""", "1 → 2 becomes 2 → 1. An empty list returns null.", "O(n) time and O(1) extra space."),
}


def reference(text):
    """Never substitute a standard solution for a variation or custom signature."""
    q = " ".join(text.lower().split()).rstrip("?.!")
    if re.fullmatch(r"(?:please )?(?:write (?:a )?code (?:for |to )?)?connect(?:ing)? "
                    r"express(?:\.?js)? (?:and|with|to) node\.?js", q):
        return _EXPRESS
    q = re.sub(r"^(?:solve|implement|code|write (?:a )?code for) ", "", q)
    q = re.sub(r" (?:in |using )?(?:js|javascript)$", "", q)
    numbered = re.fullmatch(r"leet\s*code\s*#?(\d+)(?:[.: -]+(.+))?", q)
    for number, (title, _, approach, code, example, cost) in _CASES.items():
        if numbered:
            if numbered[1] != number or numbered[2] not in (None, title):
                continue
        elif re.sub(r"^leet\s*code ", "", q) != title:
            continue
        return f"Approach\n{approach}\n\n```javascript\n{code}\n```\n\nExample\n{example}\n\nComplexity\n{cost}"
    return ""
