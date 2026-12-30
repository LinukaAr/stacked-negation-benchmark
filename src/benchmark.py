"""Run the 50 negative prompts using a local Ollama model."""
import argparse
import json
import os
import random
import time
import urllib.request
from datetime import datetime

from .constraints import MODELS, OPTIONS, ROOT, cases, score
from .evaluate import summarize_files
from .visualize import write_figures


def generate(model, prompt):
    port = int(os.environ.get("STACKED_OLLAMA_PORT", "11434"))
    payload = dict(model=model, prompt=prompt, stream=False, options=OPTIONS)
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/generate",
                                     json.dumps(payload).encode(), {"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(request, timeout=180) as response:
        data = json.load(response)
    if not data.get("done") or data.get("model") != model or not isinstance(data.get("response"), str):
        raise ValueError("Ollama returned an incomplete response or an unexpected model")
    return dict(response=data["response"], served_model=model, options=OPTIONS,
                done_reason=data.get("done_reason"), elapsed_ms=round(1000 * (time.perf_counter() - start), 1))


def run(model, output):
    rows = list(cases())
    random.Random(42).shuffle(rows)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"negative_{stamp}.jsonl"
    with path.open("x", encoding="utf-8") as log:
        print(f"Saving {model} replies to {path}")
        for row in rows:
            result = generate(model, row["prompt"])
            record = dict(row, **result, **score(row, result["response"]),
                          requested_model=model, run_type="negative", run_id=stamp)
            print(json.dumps(record, ensure_ascii=False), file=log, flush=True)
    figure_dir = output / "figures" / stamp
    write_figures(summarize_files({model: path}), figure_dir)
    print(f"Saved figures to {figure_dir}")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, required=True)
    args = parser.parse_args()
    run(args.model, ROOT / "runs")
