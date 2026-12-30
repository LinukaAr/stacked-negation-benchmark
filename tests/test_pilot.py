import csv
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import matplotlib.pyplot as plt

from src import benchmark, visualize
from src.constraints import MODELS, ROOT, cases, score
from src.evaluate import RESULTS, failures, summarize, validate


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = summarize()
        cls.rows = {}
        for path in (RESULTS / "raw").glob("*.jsonl"):
            rows = list(map(json.loads, path.read_bytes().splitlines()))
            cls.rows[rows[0]["served_model"]] = rows

    def test_cumulative_rules_and_scoring_boundaries(self):
        planned = list(cases())
        self.assertEqual(len(planned), 50)
        for i in range(0, 50, 5):
            group = planned[i:i + 5]
            for level, case in enumerate(group, 1):
                self.assertEqual(case["rules"], group[-1]["rules"][:level])
                self.assertFalse(score(case, "")["all_rules"])
                self.assertTrue(score(case, " ".join(case["required"]))["joint"])
        case = planned[4]
        self.assertTrue(score(case, "coding friday " + "x " * 22)["all_rules"])
        bad = {"case": "Coding friday", "digits": "coding friday ٣", "length": "coding friday " + "x " * 23,
               "lines": "coding\nfriday", "bang": "coding friday!"}
        for key, response in bad.items():
            self.assertEqual([k for k, passed in score(case, response)["checks"].items() if not passed], [key])
        self.assertFalse(score(case, "coding_friday")["content_proxy"])

    def test_reject_duplicate_missing_and_corrupted_rows(self):
        model = next(iter(MODELS))
        rows = self.rows[model]
        expected = {(c["task_id"], c["level"]): c for c in cases()}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cases.jsonl"
            for invalid in (rows + rows[:1], rows[:-1], [rows[0] | {"all_rules": not rows[0]["all_rules"]}, *rows[1:]],
                            [rows[0] | {"run_type": "trial"}, *rows[1:]]):
                path.write_text("\n".join(map(json.dumps, invalid)), encoding="utf-8")
                with self.assertRaises(ValueError):
                    validate(path, model, expected)

    def test_runner_replays_recorded_responses_offline(self):
        model = next(iter(MODELS))
        by_prompt = {r["prompt"]: r for r in self.rows[model]}
        def recorded(tag, prompt):
            self.assertEqual(tag, model)
            return {k: by_prompt[prompt][k] for k in ("response", "served_model", "options", "done_reason", "elapsed_ms")}
        with tempfile.TemporaryDirectory() as folder, patch.object(benchmark, "generate", side_effect=recorded):
            path = benchmark.run(model, Path(folder))
            rows = validate(path, model, {(c["task_id"], c["level"]): c for c in cases()})
            self.assertEqual(len(rows), 50)
            figures = Path(folder) / "figures" / rows[0]["run_id"]
            self.assertEqual({p.stem for p in figures.glob("*.png")}, set(visualize.FIGURES))

    def test_summaries_and_denominators(self):
        self.assertEqual(self.report, json.loads((RESULTS / "summary.json").read_bytes()))
        with (RESULTS / "summary.csv").open(newline="", encoding="utf-8") as f:
            actual = list(csv.DictReader(f))
        self.assertEqual(len(actual), 15)
        self.assertEqual(self.report["total_responses"], 150)
        expected = []
        for m, rows in self.rows.items():
            r = self.report["models"][m]
            for metrics, group in [(r["overall"], rows)] + [
                    (level, [row for row in rows if row["level"] == level["level"]]) for level in r["by_level"]]:
                self.assertEqual(metrics["n"], len(group))
                for flag, count, pct in [("all_rules", "all_rules_pass_count", "hsr_percent"),
                                         ("content_proxy", "required_words_pass_count", "required_words_percent"),
                                         ("joint", "joint_pass_count", "joint_percent")]:
                    total = sum(row[flag] for row in group)
                    self.assertEqual(metrics[count], total)
                    self.assertAlmostEqual(metrics[pct], 100 * total / len(group), places=4)
                soft = sum(sum(row["checks"].values()) / row["level"] for row in group)
                self.assertAlmostEqual(metrics["ssr_percent"], 100 * soft / len(group), places=4)
                self.assertEqual(metrics["truncated_count"], sum(row["done_reason"] == "length" for row in group))
            for level in r["by_level"]:
                self.assertEqual(level["n"], 10)
                expected.append({k: str(v) for k, v in dict(model=m, **level).items()})
            for k, data in r["constraint_failures"].items():
                self.assertEqual(data["applicable"], sum(k in row["checks"] for row in rows))
                self.assertEqual(data["failed"], sum(row["checks"].get(k) is False for row in rows))
                self.assertAlmostEqual(data["percent"], 100 * data["failed"] / data["applicable"], places=4)
            self.assertEqual(r["hsr_change_pp"], r["by_level"][-1]["hsr_percent"] - r["by_level"][0]["hsr_percent"])
        order = lambda row: (row["model"], int(row["level"]))
        self.assertEqual(sorted(actual, key=order), sorted(expected, key=order))
        self.assertIsNone(failures([])["digits"]["percent"])

    def test_four_chart_series(self):
        report = self.report
        figures = [draw(report) for draw in visualize.FIGURES.values()]
        self.addCleanup(plt.close, "all")
        line, bar, heat, pooled = [fig.axes[0] for fig in figures]
        for idx, (model, name) in enumerate(MODELS.items()):
            group = report["models"][model]
            self.assertEqual(line.lines[idx].get_label(), name)
            self.assertEqual(list(line.lines[idx].get_ydata()), [r["hsr_percent"] for r in group["by_level"]])
            self.assertEqual(bar.patches[idx].get_width(), group["overall"]["hsr_percent"])
            self.assertEqual(list(heat.images[0].get_array()[idx]),
                             [group["constraint_failures"][key]["percent"] for key in visualize.LABELS])
        ordered = sorted(report["constraint_failures"].values(), key=lambda v: -v["percent"])
        for patch_, text, row in zip(pooled.patches, pooled.texts, ordered, strict=True):
            self.assertEqual(patch_.get_width(), row["percent"])
            self.assertIn(f"({row['failed']}/{row['applicable']})", text.get_text())

    def test_readme_links_and_table(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", readme):
            self.assertTrue((ROOT / target).exists(), target)
        for model, name in MODELS.items():
            group = self.report["models"][model]
            s = group["overall"]
            self.assertIn(f"| {name} | {s['all_rules_pass_count']}/{s['n']} | {s['hsr_percent']:g}% | "
                          f"{s['ssr_percent']:.1f}% | {s['required_words_percent']:g}% | {s['joint_percent']:g}% | "
                          f"{group['hsr_change_pp']:+g} pp |", readme)
