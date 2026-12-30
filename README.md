# Stacked Negative Constraint Benchmark

A preliminary pilot study of how three locally served language models follow progressively longer lists of negative instructions. Each model writes the same short notices, invitations and reminders. Each reply is scored against the rules in its prompt.

## Research Question

How often does each model satisfy every active rule as the number of negative constraints increases from one to five?

## Benchmark Design

| Design choice | Pilot setting |
|---|---|
| Dataset | 10 AI-assisted writing tasks, each with two required words |
| Models | Qwen 2.5 3B, Llama 3.2 3B, Gemma 3 4B |
| Constraint levels | 1–5 cumulative rules per task |
| Evaluated responses | 150 total · 50 per model · 10 per model and level |
| Inference framework | Local Ollama 0.40.22 |
| Generation settings | Temperature 0 · seed 42 · maximum 160 generated tokens |

For the Friday coding workshop notice, level 1 prohibits uppercase letters. Level 2 keeps that rule and prohibits decimal digits. Level 3 adds a 24-word limit. The task and required words stay fixed. Other tasks introduce the five rules in different orders. [Task dataset](data/tasks.json)

## Results

![Hard Satisfaction Rate across five constraint levels for all three models](results/figures/stacking.png)

**Hard Satisfaction Rate (HSR)** is the percentage of replies passing every active rule. **Soft Satisfaction Rate (SSR)** averages the fraction of active rules passed in each reply, giving every reply equal weight. Joint satisfaction requires both the hard pass and both required words.

| Model | Hard passes | HSR | SSR | Required words | Joint | HSR change, L5 − L1 |
|---|---:|---:|---:|---:|---:|---:|
| Qwen 2.5 3B | 26/50 | 52% | 82.9% | 96% | 48% | -60 pp |
| Llama 3.2 3B | 38/50 | 76% | 90.0% | 100% | 76% | -10 pp |
| Gemma 3 4B | 33/50 | 66% | 86.7% | 100% | 66% | -30 pp |

![Failure percentage by model and constraint, using only replies where each rule applied](results/figures/heatmap.png)

- All three models passed 80% of level 1 prompts. At level 5, Llama passed 70%, Gemma 50% and Qwen 20%.
- The digit restriction failed in 44 of 90 applicable replies (48.9%), the highest failure rate of the five rules.
- All 90 replies subject to the exclamation-mark restriction satisfied it.

[Overall performance](results/figures/overall.png) · [Failure counts and denominators](results/figures/constraint_failures.png)

[Raw replies](results/raw/) · [Summary JSON](results/summary.json) · [Level summary CSV](results/summary.csv) · [Experiment notes](results/experiment_notes.md)

## Quick Start

With Python 3.13, regenerate the summaries and four 300 DPI figures from the included replies.

```sh
python -m pip install -r requirements.txt
python -m src.visualize
python -m unittest discover -s tests
```

For a separate benchmark run, start Ollama with the matching model build installed. New replies go into `runs/`.

```sh
python -m src.benchmark --model llama3.2:3b
```

## Limitations

- Ten tasks give ten observations per model at each level. Repeating the same tasks makes the levels dependent.
- Rule difficulty and exposure vary. For each model, the digit restriction appears in two prompts at level 1 and all ten at level 5. These comparisons cannot isolate the effect of stack size.
- Required-word matching can pass a reply that omits details or introduces unsupported facts.
- One Qwen reply required CPU recovery and another reached the token limit. The truncated reply was scored as received. Hardware timings were excluded from comparisons.
