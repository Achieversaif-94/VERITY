# VERITY — Verifiable Execution Runtime for AI Agents

> **"Stop trusting your agents. Verify them."**

Most AI agent frameworks run on a "trust me, bro" architecture. The LLM runs a step, writes a confident summary, and the framework marks it green. If the model hallucinated, silently failed, or lied about writing a file, you don't find out until something breaks downstream.

VERITY takes a different approach. It enforces one non-negotiable rule:

> **A task can ONLY transition to `passed` if its output includes an `Evidence` object that passes the tool's deterministic `verify()` function. Raw LLM text is never accepted as evidence.**

If the artifact on disk doesn't hash properly, or the verification check fails, the task fails. No exceptions. It is agent infrastructure built on auditability, hash-chained traces, and strict verification.

![VERITY Console](assets/console.png)

[![Live Demo](https://img.shields.io/badge/LIVE_DEMO-Play_with_the_Console-brightgreen?style=for-the-badge&logo=vercel)](https://verity-eight-fawn.vercel.app/)

---

## Why VERITY?

In traditional CI/CD, you don't take a developer's word that "it compiles on my machine"—you run the test suite. In AI agents, we still mostly take the LLM's word for it.

VERITY wraps agent execution in a deterministic loop:

1. **Plan:** The LLM proposes a typed DAG of tasks.
2. **Execute:** The scheduler runs the actual tools (file ops, Python, web fetch, etc.).
3. **Verify:** The verifier checks the physical artifacts on disk (hashes, exact file contents, CSV outputs).
4. **Replan:** If a task fails, the replanner asks the LLM for a minimal diff to patch the DAG—without re-running branches that already passed.
5. **Audit:** Every event is written to a tamper-evident, hash-chained JSONL trace.

---

## Core Architecture (8 Modules)

- **`plan.py`** — Emits a typed DAG and rejects cycles or missing dependencies before execution starts.
- **`tools.py`** — 6 built-in tools (`read_file`, `write_file`, `run_python`, `grep`, `csv_query`, `http_fetch`), each with a strict JSON schema and a pure, deterministic `verify()` function.
- **`sched.py`** — Topological DAG scheduler that runs independent branches in parallel with `asyncio`.
- **`exec.py`** — Executes tools, captures artifacts, and enforces token and time budgets.
- **`verify.py`** — Validates artifact hashes and runs the deterministic code checks.
- **`replan.py`** — Requests a **diff only** (add, remove, or modify nodes) on failure instead of rewriting the entire plan.
- **`trace.py`** — Append-only event log where each entry is cryptographically chained: `sha256(prev_hash + event)`.
- **`serve.py` & `web/`** — Live SSE backend and React console for real-time visualization and replay scrubbing.

---

## Benchmark Results

No "LLM-as-a-judge" here. The benchmark suite has **40 tasks** across 4 categories, graded by a strict Python script that inspects the actual files on disk.

Run it yourself with `python -m verity.bench`.

**Latest Run (Free Tier: Groq `llama-3.3-70b` primary, Gemini `flash` fallback)**

| Category | Tasks | Success Rate | Mean Tokens | Mean Latency | Total Replans |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `file_ops` | 10 | **90%** (9/10) | 372 | 772ms | 5 |
| `csv_compute` | 10 | **90%** (9/10) | 668 | 1,242ms | 6 |
| `web_extract` | 10 | **90%** (9/10) | 618 | 14,005ms | 6 |
| `chains_3step` | 10 | **80%** (8/10) | 366 | 668ms | 4 |
| **Overall** | **40** | **87.5% (35/40)** | **506** | **4,172ms** | **21** |

*Note: `web_extract` latency is skewed by real `http_fetch` calls to `example.com` and Gemini API timeouts during complex replans. Local tool execution itself is sub-100ms.*

---

## The Replay Scrubber

Because every event is hash-chained, you can step back through any execution:

```bash
verity replay traces/20261130-120000.jsonl
This re-runs the deterministic verify() checks against the saved artifacts on disk, proving the trace wasn't tampered with. In the web console, you can scrub the bottom timeline like a video player to watch the DAG build state-by-state and inspect the exact SHA-256 hash of every artifact at that millisecond.

Quick Start
Local Setup
Install dependencies

Bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
pip install -e .
Configure API keys (Groq is free and fast)

Bash
cp .env.example .env
# Edit .env and add GROQ_API_KEY and GEMINI_API_KEY
Run a single task

Bash
verity run bench/tasks/file_ops/write_read_roundtrip/task.yaml --watch
Run the full benchmark

Bash
verity bench
Launch the web console

Bash
cd web && npm install && npm run build && cd ..
verity serve --trace bench/runs/live/trace.jsonl --port 8010
Run via Docker
If you prefer containers, spin up the backend and frontend together with one command:

Bash
docker-compose up --build
Then open http://localhost:8010.

Honest Limitations
A verifiable runtime is only as strong as its verifier. Here is where VERITY falls short today:

Replay checks artifacts, not side-effects. verity replay re-verifies saved files on disk. It does not re-run http_fetch or run_python, since re-executing live side-effects is inherently non-deterministic.

The LLM is still the ceiling. The runtime catches failures reliably, but if the model writes a broken regex, verify() will fail and the replanner may still struggle to recover.

Not built for massive scale. Traces are stored as raw JSONL. This works smoothly up to ~10,000 events; beyond that, you'd want SQLite in WAL mode or a proper event store like Kafka.

No secure sandbox. run_python uses subprocess.run directly. It is not isolated against untrusted or malicious code—wrap it in Docker or gVisor before running untrusted prompts.

Free-tier rate limits. Gemini's free tier rate-limits (HTTP 429) aggressively, which adds latency spikes during heavy replanning.

Stack & Anti-Scope
Backend: Python 3.11, asyncio, Pydantic v2, sqlite3 (stdlib), httpx

Frontend: React, Vite, TypeScript, Tailwind CSS, React Flow, Recharts

LLMs: Groq (primary), Gemini (fallback)

Deliberately excluded: No mandatory Docker, no GPU, no local weights, no vector DB, no fine-tuning, and no auth or chat-UI bloat. Just a focused, verifiable execution engine.

Built as a proof of concept that AI agents can be rigorous, auditable, and structurally verifiable.
