"""Extract explicit choices without consulting the answer key."""
import re


def parse_choice(reply, options):
    text = re.sub(r"[*$]+", "", reply).replace(chr(96), "").strip()
    text = re.sub(r"\\(?:boxed|text|mathrm)\{([^{}]+)\}", r"\1", text)
    picks = set()
    for line in text.splitlines():
        line = line.strip().rstrip(".! ").upper()
        if not line:
            continue
        marked = re.match(
            r"^(?:(?:THE )?(?:FINAL |CORRECT )?(?:ANSWER|OPTION|CHOICE|RESULT)"
            r"\b(?: IS)?\s*[:=\-]?\s*)(?:OPTION\s+)?", line)
        if marked:
            line = line[marked.end():]
        m = re.fullmatch(
            r"(?:\(?([A-D])\)?(?:[.:\-]?\s*(?:INR\s*)?(\d+))?|(?:INR\s*)?(\d+))"
            r"(?:\s*(?:KM/H|KMPH|BALLS|RUPEES))?", line)
        if not m:
            if marked or re.match(r"^\(?[A-D]\)?\s*(?:OR\b|/|,|AND\b)", line):
                return None
            continue
        letter, value, number = m.groups()
        if number and not marked and len(text.splitlines()) > 1:
            continue
        if value or number:
            digits = value or number
            if len(digits) > 9 or int(digits) not in options:
                return None
            mapped = "ABCD"[options.index(int(digits))]
            if letter and letter != mapped:
                return None
            letter = mapped
        picks.add(letter)
    return picks.pop() if len(picks) == 1 else None
