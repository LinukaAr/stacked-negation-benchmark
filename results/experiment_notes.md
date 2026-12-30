# Stacked negative instruction pilot

These are the collection notes for the completed pilot. Filenames and commands below refer to the original collection workspace. The repository contains the three final logs in [raw/](raw/). The current offline entry point, `python -m src.visualize`, reads those logs to regenerate the expanded summaries and figures. The publication cleanup involved no additional inference.

The current CSV contains one row per model and level. The JSON also reports overall metrics, level 5 minus level 1 HSR in percentage points, truncation keys and rule-specific counts. SSR is the arithmetic mean of the fraction of active rules passed by each response. Each response therefore has equal weight in the overall SSR. Rule failure percentages use only responses where the rule was active, including truncated responses.

Local runs on 30 December 2026 (UTC+05:30). Each model received the same ten tasks at five cumulative negative-rule levels. The full-batch order used Python's seeded shuffle (42). Recovery skipped every case with a saved reply.

## Model builds and source logs

| Requested and served tag | Installed model ID | Run ID | Source copied into the ZIP |
|---|---|---|---|
| `qwen2.5:3b` | `357c53fb659c` | `20261230_163946_669793` | `resumed_negative_20261230_163946_669793.jsonl` |
| `llama3.2:3b` | `a80c4f17acd5` | `20261230_173113_938874` | `negative_20261230_173113_938874.jsonl` |
| `gemma3:4b` | `a2af6cc3eb7f` | `20261230_173527_636791` | `negative_20261230_173527_636791.jsonl` |

## Generation and hardware

Python 3.13.15, Ollama 0.40.22, Windows 11 build 26300. Local Ollama generated the responses with streaming disabled, temperature 0, seed 42 and num_predict 160. During inference, `ollama ps` reported the llamacpp runner and a 4,096-token context. The machine had 15.71 GiB visible RAM and an NVIDIA GeForce RTX 3050 6GB Laptop GPU (6,144 MiB, driver 617.71).

The desktop server log shows that Qwen offloaded 37/37 layers to the GPU before the original batch. It recorded 32 successful generation requests in that batch before request 33 failed. The earlier recovery recorded CUDA allocation failures ("cudaMalloc failed: out of memory", requested buffer 1923955712 bytes) at tasks 7/3 and 9/5. No reply was available from those requests.

At the start of this session, 6,001 MiB of GPU memory was free. The existing server completed 17 more Qwen replies on GPU. Task 3 level 4 returned HTTP 500 ("prediction aborted, token repeat limit reached") on three attempts and again on three attempts after reloading Qwen. A separate CPU server completed that one missing case on its first attempt. `ollama ps` confirmed 100% GPU during the GPU recovery and 100% CPU during the CPU recovery. Elapsed times remain in the raw rows. No latency measurements were pooled.

The only benchmark code change lets `STACKED_OLLAMA_PORT` select the loopback port in `stacked_start.py`. It defaults to 11434 and leaves the request payload intact. The CPU server ran with process-local `OLLAMA_HOST=127.0.0.1:11435`, `CUDA_VISIBLE_DEVICES=-1` and `OLLAMA_VULKAN=0`. The recovery client used `STACKED_OLLAMA_PORT=11435`. The temporary server was stopped when that recovery finished.

## Commands

- Environment checks: `python --version`, `ollama --version`, `ollama list`, `ollama ps` and `nvidia-smi`.
- Qwen: `python resume_stacked.py --check`, then `python resume_stacked.py`. After the repeat-limit error, `ollama stop qwen2.5:3b` unloaded the model for a fresh attempt. The final recovery used `ollama serve` on the temporary CPU port and the same resume command. A final `python resume_stacked.py --check` verified all 50 rows.
- Llama: `python stacked_start.py --model llama3.2:3b --full`.
- Gemma: `python stacked_start.py --model gemma3:4b --full`.
- Between full runs: `ollama stop llama3.2:3b`.
- Read-only checks: `python resume_stacked.py negative_20261230_173113_938874.jsonl --check` and `python resume_stacked.py negative_20261230_173527_636791.jsonl --check`.

Llama and Gemma each finished in a single full run on the desktop server. The processor reading during each run was 100% GPU.

## Validation

The three JSONLs are byte-for-byte copies of the final source logs shown above. They contain 150 nonempty responses, 50 distinct (task_id, level, arm) keys per model and ten tasks per level. No case is missing. All three models used identical case definitions. Every prompt, active rule list and required-word list matched `stacked_start.cases()`. The saved checks, all_rules, content_proxy and joint fields matched `stacked_start.score()` applied to each raw reply. Each file has one run ID, one matching requested and served model tag, the expected options and only negative full-batch rows.

The original 32-row Qwen log retains its starting SHA-256 (`be01d310bab0a4647b054a298945b612143e10a1429277eb92ec0544c3cc8bcb`). Its bytes are the prefix of the combined log. Both separate trial files were excluded and their hashes were checked against the pre-run values. Every saved response, including rule failures and length-limited replies, was retained once.

| Model | Missing | Truncated | Truncated task/level |
|---|---:|---:|---|
| `qwen2.5:3b` | 0 | 1 | 3/3 |
| `llama3.2:3b` | 0 | 0 | None |
| `gemma3:4b` | 0 | 0 | None |

The summary has 15 model-by-level rows. For each group, HSR (%) is 100 times the count of nonempty replies passing all active rules divided by n. The required-word count checks for both words under the benchmark's case-insensitive word matching. The joint count requires both content and rule checks to pass. Keyword presence alone does not establish semantic quality. Truncation uses Ollama's length termination reason. Truncated replies are included in n and scored as received.

The archive check reads back all five members, checks ZIP integrity, revalidates the three archived JSONLs, recomputes the 15 summary rows and checks the counts against the archived CSV.
