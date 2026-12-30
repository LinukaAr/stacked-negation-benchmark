"""Validate the published JSONLs and regenerate their descriptive statistics."""
import csv
import json
from statistics import mean

from .constraints import MODELS, OPTIONS, ROOT, RULES, cases, score

RESULTS = ROOT / "results"


def validate(path, model, expected):
    rows = []
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        r = json.loads(line)
        key = (r["task_id"], r["level"])
        if key not in expected or key in seen:
            raise ValueError(f"{path.name}:{number} duplicate or unknown case {key}")
        case = expected[key]
        if (r["requested_model"] != model or r["served_model"] != model or r["options"] != OPTIONS
                or r["run_type"] != "negative" or r["done_reason"] not in {"stop", "length"}
                or not isinstance(r["response"], str) or not r["response"].strip()):
            raise ValueError(f"{path.name}:{number} unexpected generation metadata or missing reply")
        actual = score(case, r["response"])
        if any(r[k] != value for k, value in (case | actual).items()):
            raise ValueError(f"{path.name}:{number} prompt, rules, keywords or score mismatch")
        seen.add(key)
        rows.append(r | actual)
    if seen != expected.keys() or len({r["run_id"] for r in rows}) != 1:
        raise ValueError(f"{path.name} incomplete case set or mixed run IDs")
    return rows


def rate(count, total):
    return round(100 * count / total, 4)


def metrics(rows):
    n = len(rows)
    hard, content, joint = (sum(r[k] for r in rows) for k in ("all_rules", "content_proxy", "joint"))
    soft = mean(sum(r["checks"].values()) / len(r["checks"]) for r in rows)
    return dict(n=n, all_rules_pass_count=hard, hsr_percent=rate(hard, n),
                ssr_percent=round(100 * soft, 4), required_words_pass_count=content,
                required_words_percent=rate(content, n), joint_pass_count=joint,
                joint_percent=rate(joint, n), truncated_count=sum(r["done_reason"] == "length" for r in rows))


def failures(rows):
    result = {}
    for rule in RULES:
        checks = [r["checks"][rule] for r in rows if rule in r["rules"]]
        missed = checks.count(False)
        result[rule] = dict(failed=missed, applicable=len(checks),
                            percent=rate(missed, len(checks)) if checks else None)
    return result


def summarize(raw=RESULTS / "raw"):
    files = {m: raw / (m.replace(":", "_") + "_negative.jsonl") for m in MODELS}
    if set(raw.glob("*.jsonl")) != set(files.values()):
        raise ValueError("Expected exactly one final JSONL for each pilot model")
    return summarize_files(files)


def summarize_files(files):
    expected = {(c["task_id"], c["level"]): c for c in cases()}
    if set(expected) != {(task, level) for task in range(1, 11) for level in range(1, 6)}:
        raise ValueError("Unexpected task or level coverage in dataset")
    models = {}
    all_rows = []
    for model, path in files.items():
        rows = validate(path, model, expected)
        levels = [dict(level=i, **metrics([r for r in rows if r["level"] == i])) for i in range(1, 6)]
        models[model] = dict(overall=metrics(rows), by_level=levels, constraint_failures=failures(rows),
                             hsr_change_pp=levels[-1]["hsr_percent"] - levels[0]["hsr_percent"],
                             truncated_cases=[dict(task_id=r["task_id"], level=r["level"]) for r in rows
                                              if r["done_reason"] == "length"])
        all_rows.extend(rows)
    return dict(total_responses=len(all_rows), models=models, constraint_failures=failures(all_rows),
                applicable_by_level={str(i): {k: sum(k in r["rules"] for r in all_rows if r["level"] == i)
                                              for k in RULES} for i in range(1, 6)})


def write_summary(report, directory=RESULTS):
    (directory / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    rows = [dict(model=m, **row) for m, result in report["models"].items() for row in result["by_level"]]
    with (directory / "summary.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    write_summary(summarize())
