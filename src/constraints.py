"""Case definitions and scoring for the negative-only pilot."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "case": ("Do not use uppercase English letters.", lambda s: not re.search("[A-Z]", s)),
    "digits": ("Do not use decimal digits.", lambda s: not any(c.isdecimal() for c in s)),
    "length": ("Do not exceed 24 whitespace-separated words.", lambda s: len(s.split()) <= 24),
    "lines": ("Do not write more than one line of text.", lambda s: len(s.splitlines()) <= 1),
    "bang": ("Do not include the character '!'.", lambda s: "!" not in s),
}
MODELS = {"qwen2.5:3b": "Qwen 2.5 3B", "llama3.2:3b": "Llama 3.2 3B", "gemma3:4b": "Gemma 3 4B"}
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 160}


def cases():
    tasks = json.loads((ROOT / "data/tasks.json").read_text(encoding="utf-8"))
    for i, task in enumerate(tasks):
        order = list(RULES) if i < 5 else list(reversed(RULES))
        offset = i % 5
        order = order[offset:] + order[:offset]
        a, b = task["required"]
        base = f"{task['task']} Include the words '{a}' and '{b}' in any letter case. Return just the message."
        for level in range(1, 6):
            rules = order[:level]
            prompt = "\n".join([base, *(RULES[k][0] for k in rules)])
            yield dict(task_id=task["task_id"], level=level, arm="negative", prompt=prompt,
                       required=[a, b], rules=rules)


def score(case, response):
    text = response.strip()
    checks = {k: bool(RULES[k][1](text)) for k in case["rules"]}
    words = set(re.findall(r"\w+", text.casefold()))
    content = all(word in words for word in case["required"])
    hard = bool(text) and all(checks.values())
    return dict(checks=checks, all_rules=hard, content_proxy=content, joint=hard and content)
