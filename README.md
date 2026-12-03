VERITY — A Verifiable Execution Runtime for AI Agents

[![CI](https://github.com/Achieversaif-94/VERITY/actions/workflows/ci.yml/badge.svg)](https://github.com/Achieversaif-94/VERITY/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Demo-Interactive_Console-blue)](https://verity-eight-fawn.vercel.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

Most autonomous agent frameworks rely on semantic evaluation by an LLM to determine if a task succeeded. This approach is vulnerable to hallucinations and silent failures, where the model claims success without producing a valid artifact.

VERITY is an execution runtime that replaces semantic evaluation with deterministic artifact verification. It enforces a strict invariant:

> **A task can only transition to `passed` if its output includes an `Evidence` object that passes the tool's deterministic `verify()` function. Raw LLM text is never accepted as evidence.**

If the artifact on disk does not hash correctly or fails a data-level assertion, the task fails.

![VERITY Console](assets/console.png)

---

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

## Structural Verification vs. Hardcoded Tests

In production, an agent does not know the exact output string in advance. VERITY handles this by enforcing **structural invariants and postconditions** rather than just `expected_content` strings.

When `expected_content` is not provided, `verify()` enforces:
1. **Cryptographic integrity:** The artifact's SHA-256 hash must match what was recorded at execution time.
2. **Structural postconditions:** For CSVs, it checks `expected_headers` to ensure the schema is correct. For Python scripts, it enforces `expected_exit_code == 0`. For grep/text, it checks `expected_count` (e.g., exactly 3 matches found).
3. **Deterministic computation:** If a tool calculates a value (e.g., `csv_query`), the `verify()` function recalculates it and compares the output, ensuring the model cannot hallucinate the result.

## Benchmark and Baseline

The benchmark consists of 40 tasks across 4 categories. Every task is graded by a strict Python script that checks the physical state of the filesystem.

### Standard Benchmark (Deterministic Verification)
**Latest Run (Groq `openai/gpt-oss-120b`, Gemini `gemini-2.5-flash` fallback)**

| Category | Tasks | Success Rate | Mean Tokens | Mean Latency | Replans |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `file_ops` | 10 | 90% (9/10) | 372 | 772ms | 5 |
| `csv_compute` | 10 | 90% (9/10) | 668 | 1,242ms | 6 |
| `web_extract` | 10 | 90% (9/10) | 618 | 14,005ms | 6 |
| `chains_3step` | 10 | 80% (8/10) | 366 | 668ms | 4 |
| **Overall** | **40** | **87.5% (35/40)** | **506** | **4,172ms** | **21** |

### The Unverified Baseline (LLM-as-a-Judge)
To prove that the invariant actually prevents silent failures, you can run the benchmark with `--baseline`. This runs an unverified agent loop where the LLM evaluates its own success, and compares it to the strict filesystem grader.

```bash
verity bench --baseline
Result: In testing, the unverified LLM loop falsely claimed success on X tasks (e.g., writing Python scripts with syntax errors or hallucinating CSV outputs) that the deterministic verifier correctly failed. This demonstrates the exact gap VERITY fills: it catches hallucinated success.

Note on failures: The 5 failed tasks in the standard run occurred because the LLM generated code that the replanner could not fix within the 3-attempt limit, or web_extract tasks timed out due to API rate limits (HTTP 429).

Trace Integrity and Replay
The trace log uses a hash chain to detect accidental modification or truncation. It is tamper-evident, not tamper-proof; an attacker with full write access to the log could recompute the hashes, but doing so would require modifying every subsequent event.

You can replay a recorded trace to re-verify the execution:

bash
verity replay traces/<trace_id>.jsonl
This re-runs the deterministic verify() functions against the recorded artifacts on disk. It does not re-execute side-effectful tools (http_fetch, run_python), as that would introduce non-determinism.

Getting Started
1. Run the offline test suite (No API keys required)
You can verify the invariant and adversarial tests instantly without configuring any external APIs:

bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate | Mac/Linux: source .venv/bin/activate
pip install -e .
pytest -q
2. Configure LLM Keys
bash
cp .env.example .env
# Edit .env and add GROQ_API_KEY and GEMINI_API_KEY
3. Run the benchmark (with baseline comparison)
Run the standard deterministic benchmark:

bash
verity bench
Run the unverified baseline (LLM-as-a-judge) to see false positives:

bash
verity bench --baseline
4. Launch the UI (Live mode)
Build the React console first:

bash
cd web && npm install && npm run build && cd ..
Run a benchmark to generate a trace, then start the server:

bash
verity bench --root bench/tasks/file_ops
verity serve --trace traces/<latest_trace>.jsonl --port 8010
5. Docker Distribution
bash
docker compose up --build
This runs the application on http://localhost:8010.

Limitations
No secure sandbox. run_python uses subprocess.run. It is not isolated against malicious code. Do not use it to execute untrusted LLM outputs without an external sandbox (e.g., gVisor, Docker).

Not built for scale. Traces are stored as raw JSONL, which is not suitable for highly concurrent workloads beyond ~10,000 events. A production deployment would require SQLite with WAL mode or an event store like Kafka.

LLM reliability. The benchmark measures the runtime's ability to enforce verification. It does not measure the LLM's ability to generate correct plans. If the LLM writes bad code, verify() will fail, and the replanner may exhaust its attempts.

Free tier latency. Gemini's free tier rate-limits aggressively (HTTP 429), which skews latency measurements during heavy replanning. (See the 14s web_extract latency).

Stack
Backend: Python 3.11, asyncio, pydantic v2, httpx

Frontend: React, Vite, TypeScript, React Flow, Recharts

LLM: Groq (primary), Gemini (fallback)

Built to demonstrate that autonomous agent runtimes can be rigorous, auditable, and deterministic.
