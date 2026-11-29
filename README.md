# VERITY — Verifiable Execution Runtime for AI Agents

> **"Stop trusting your agents. Verify them."**

Most autonomous AI agent frameworks run on a "trust me, bro" architecture. The LLM does a task, generates a text response, and the framework marks it green. If the model hallucinated, silently failed, or lied, you won't find out until it's too late. 

VERITY is a different kind of runtime. It enforces a single, non-negotiable invariant:

> **A task can ONLY transition to `passed` if its output includes an `Evidence` object that passes the tool's deterministic `verify()` function. Raw LLM text is never accepted as evidence.**

If the artifact on disk doesn't hash correctly, or the code check fails, the task fails. No exceptions. It is AI infrastructure built on auditability, hash-chained tracing, and structural rigidity.

![VERITY Console](assets/console.png)

---

## Why VERITY?

In traditional CI/CD, you don't trust a developer who says "it compiles on my machine." You run the tests. In the AI agent space, we currently just trust the LLM when it says "I finished the task." 

VERITY fixes this by wrapping execution in a deterministic envelope:
1. **The LLM proposes a plan** (a typed DAG of tasks).
2. **The Scheduler runs the tools** (file ops, python, web fetch, etc.).
3. **The Verifier checks the physical artifacts** on disk (hashes, exact file contents, CSV outputs).
4. **If a task fails, the Replanner generates a minimal diff** to fix the DAG, without re-running successful branches.
5. **Every event is logged** to a tamper-evident, hash-chained JSONL file.

## Core Architecture (The 8 Modules)

- **`plan.py`** — The Planner emits a typed DAG. Rejects cycles and missing dependencies before execution even starts.
- **`tools.py`** — 6 built-in tools (`read_file`, `write_file`, `run_python`, `grep`, `csv_query`, `http_fetch`). Each has a strict JSON schema and a pure, deterministic `verify()` function.
- **`sched.py`** — Topological DAG scheduler. Runs independent branches in parallel using `asyncio`.
- **`exec.py`** — Runs the tool, captures artifacts, enforces token/time budgets.
- **`verify.py`** — The heart of the system. Validates the artifact hash and runs the deterministic code check.
- **`replan.py`** — When a tool fails, it asks the LLM for a **diff only** (add/remove/modify nodes). It never rewrites the whole plan.
- **`trace.py`** — An append-only log where every event is cryptographically chained: `sha256(prev_hash + event)`.
- **`serve.py` / `web/`** — A live SSE backend and a React console for real-time visualization and replay scrubbing.

## 📊 Benchmark Results (The Proof)

We don't do "LLM-as-a-judge" here. The benchmark consists of **40 tasks** across 4 categories. Every task is graded by a strict Python script that reads the actual files on disk.

To run it yourself: `python -m verity.bench`

**Latest Run (Free Tier: Groq `llama-3.3-70b` primary, Gemini `flash` fallback)**

| Category | Tasks | Success Rate | Mean Tokens | Mean Latency | Total Replans |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `file_ops` | 10 | **90%** (9/10) | 372 | 772ms | 5 |
| `csv_compute` | 10 | **90%** (9/10) | 668 | 1,242ms | 6 |
| `web_extract` | 10 | **90%** (9/10) | 618 | 14,005ms | 6 |
| `chains_3step` | 10 | **80%** (8/10) | 366 | 668ms | 4 |
| **Overall** | **40** | **87.5% (35/40)** | **506** | **4,172ms** | **21** |

*Note: The `web_extract` latency is skewed by real `http_fetch` network calls to `example.com` and the Gemini API timing out on complex replans. Tool execution time is sub-100ms.*

## 🔍 The Replay Scrubber

Because every event is hash-chained, you can time-travel through an execution. 

```bash
verity replay traces/20261130-120000.jsonl
