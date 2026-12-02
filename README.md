# VERITY — A Verifiable Execution Runtime for AI Agents

[![CI](https://github.com/Achieversaif-94/VERITY/actions/workflows/ci.yml/badge.svg)](https://github.com/Achieversaif-94/VERITY/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Demo-Interactive_Console-blue)](https://verity-eight-fawn.vercel.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

Most autonomous agent frameworks rely on semantic evaluation by an LLM to determine if a task succeeded. This approach is vulnerable to hallucinations and silent failures, where the model claims success without producing a valid artifact. 

VERITY is an execution runtime that replaces semantic evaluation with deterministic artifact verification. It enforces a strict invariant:

> A task can only transition to `passed` if its output includes an `Evidence` object that passes the tool's deterministic `verify()` function. Raw LLM text is never accepted as evidence.

If the artifact on disk does not hash correctly or fails a data-level assertion (e.g., checking a file's contents against a strict `expected_content` definition), the task fails.

![VERITY Console](assets/console.png)

## Architecture

The runtime is composed of eight modules:
- **`plan.py`** — Parses a YAML task definition into a typed DAG. Rejects cycles and missing dependencies before execution.
- **`tools.py`** — Six built-in tools (`read_file`, `write_file`, `run_python`, `grep`, `csv_query`, `http_fetch`). Each has a deterministic `verify()` function.
- **`sched.py`** — Topological DAG scheduler with asyncio parallelism for independent branches.
- **`exec.py`** — Executes tools, captures artifacts, and enforces time/token budgets.
- **`verify.py`** — The invariant enforcement layer. Validates the artifact hash and executes the deterministic code check.
- **`replan.py`** — On failure, requests a minimal DAG diff (`add`/`remove`/`modify` nodes) from the LLM. Never rewrites the whole plan.
- **`trace.py`** — An append-only log where every event is hash-chained (`sha256(prev_hash + event)`).
- **`serve.py` / `web/`** — A Server-Sent Events (SSE) backend and a React console for live visualization and replay.

## Benchmark Results

The benchmark consists of 40 tasks across 4 categories. Unlike "LLM-as-a-judge" benchmarks, every task is graded by a strict Python script that checks the physical state of the filesystem.

**Latest Run (Groq `llama-3.3-70b`, Gemini `flash` fallback)**

| Category | Tasks | Success Rate | Mean Tokens | Mean Latency | Replans |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `file_ops` | 10 | 90% (9/10) | 372 | 772ms | 5 |
| `csv_compute` | 10 | 90% (9/10) | 668 | 1,242ms | 6 |
| `web_extract` | 10 | 90% (9/10) | 618 | 14,005ms | 6 |
| `chains_3step` | 10 | 80% (8/10) | 366 | 668ms | 4 |
| **Overall** | **40** | **87.5% (35/40)** | **506** | **4,172ms** | **21** |

*Note on failures:* The 5 failed tasks occurred because the LLM generated Python scripts with syntax errors that the replanner could not fix within the 3-attempt limit, or because the `web_extract` tasks timed out due to Gemini API rate limits (HTTP 429). 
*Note on latency:* The `web_extract` latency is skewed by real network calls and API timeouts. Tool execution time itself is sub-100ms.

## Adversarial Testing

To prove that the invariant holds against hallucinating or malicious agents, the test suite (`tests/test_adversarial.py`) includes specific failure modes:
- **Fake content:** The LLM writes "fake data" when "true data" was expected. `verify()` rejects it.
- **Fake stdout:** The Python script prints "fake success". `verify()` rejects it.
- **Tampered artifacts:** The artifact is modified on disk after the tool finishes. `verify()` detects the hash mismatch.

## Trace Integrity and Replay

The trace log uses a hash chain to detect accidental modification or truncation. It is **tamper-evident**, not tamper-proof; an attacker with full write access to the log could recompute the hashes, but doing so would require modifying every subsequent event.

You can replay a recorded trace to re-verify the execution:
```bash
verity replay traces/<trace_id>.jsonl
This re-runs the deterministic verify() functions against the recorded artifacts on disk. It does not re-execute side-effectful tools (http_fetch, run_python), as that would introduce non-determinism.

In the live Web Console, you can drag the replay scrubber to step through the DAG state-by-state.

Getting Started
1. Installation
bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate | Mac/Linux: source .venv/bin/activate
pip install -e .
2. Configuration
bash
cp .env.example .env
# Edit .env and add GROQ_API_KEY and GEMINI_API_KEY
3. Execution
Run a single task with live logging:

bash
verity run bench/tasks/file_ops/write_read_roundtrip/task.yaml --watch
Run the full benchmark:

bash
verity bench
Run with strict mode (disables LLM replanning, aborts on first failure):

bash
verity bench --strict
Launch the local UI:

bash
cd web && npm install && npm run build && cd ..
verity serve --trace bench/runs/live/trace.jsonl --port 8010
4. Docker Distribution
A Dockerfile and docker-compose.yml are provided to bundle the backend and frontend for distribution:

bash
docker-compose up --build
This runs the application on http://localhost:8010.

Limitations
No secure sandbox. run_python uses subprocess.run. It is not isolated against malicious code. Do not use it to execute untrusted LLM outputs without an external sandbox (e.g., gVisor, Docker).

Not built for scale. Traces are stored as raw JSONL, which is not suitable for highly concurrent workloads beyond ~10,000 events. A production deployment would require SQLite with WAL mode or an event store like Kafka.

LLM reliability. The benchmark measures the runtime's ability to enforce verification. It does not measure the LLM's ability to generate correct plans. If the LLM writes bad code, verify() will fail, and the replanner may exhaust its attempts.

No baseline comparison. This version does not include a formal baseline comparing the runtime against an unverified agent loop. This is planned for future work.

Free tier latency. Gemini's free tier rate-limits aggressively (HTTP 429), which skews latency measurements during heavy replanning.

Stack
Backend: Python 3.11, asyncio, pydantic v2, httpx

Frontend: React, Vite, TypeScript, React Flow, Recharts

LLM: Groq (primary), Gemini (fallback)

Built to demonstrate that autonomous agent runtimes can be rigorous, auditable, and deterministic.
