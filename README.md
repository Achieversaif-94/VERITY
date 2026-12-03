# VERITY — A Verifiable Execution Runtime for AI Agents

[![CI](https://github.com/Achieversaif-94/VERITY/actions/workflows/ci.yml/badge.svg)](https://github.com/Achieversaif-94/VERITY/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Demo-Interactive_Console-blue)](https://verity-eight-fawn.vercel.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

Most autonomous agent frameworks rely on an LLM to evaluate if a task succeeded. This is a problem. If an agent writes a Python script that crashes but the LLM hallucinates a text response saying "I finished," a standard framework marks it as `PASSED`. You don't find out until production breaks.

I built VERITY to solve this. It is an execution runtime that enforces one strict rule:

> **A task can only transition to `passed` if its output includes an `Evidence` object that passes a deterministic `verify()` function. Raw LLM text is never accepted.**

If the artifact on disk doesn't hash correctly, or fails a structural check, the task fails.

![VERITY Console](assets/console.png)

---

## How It Works (The 8 Modules)

- **`plan.py`** — Parses a YAML task definition into a typed DAG. Rejects cycles and missing dependencies before execution starts.
- **`tools.py`** — Six built-in tools (`read_file`, `write_file`, `run_python`, `grep`, `csv_query`, `http_fetch`). Each has a deterministic `verify()` function.
- **`sched.py`** — Topological DAG scheduler with `asyncio` parallelism for independent branches.
- **`exec.py`** — Executes tools, captures artifacts, and enforces time/token budgets.
- **`verify.py`** — The invariant enforcement layer. Validates artifact hashes and executes structural code checks.
- **`replan.py`** — On failure, requests a minimal DAG diff (`add`/`remove`/`modify` nodes) from the LLM. Rejects any diff that tries to modify or delete a node that already passed.
- **`trace.py`** — An append-only log where every event is hash-chained (`sha256(prev_hash + event)`).
- **`serve.py` / `web/`** — A Server-Sent Events (SSE) backend and a React console for live visualization.

## Two Hard Problems I Had to Solve

### 1. The TOCTOU Bug (Content-Addressed Storage)
Originally, I tracked artifacts by their file path (e.g., `out.txt`). But if Node A writes `out.txt`, passes verification, and then Node B overwrites `out.txt`, replaying the trace would falsely report a hash mismatch. 

To fix this Time-of-Check to Time-of-Use (TOCTOU) flaw, I implemented a **Content-Addressed Storage (CAS)** layer. When a tool writes a file, `exec.py` copies the bytes to `.verity/blobs/<sha256>`. The trace points to this immutable blob, not the working directory. Replay is now immune to downstream file mutations.

### 2. The Oracle Problem (Structural vs. Semantic Verification)
If an agent writes a CSV with the correct headers but fills it with hallucinated numbers, a simple hash check will pass it. 

VERITY handles this by supporting **Structural Postconditions**. Instead of just hardcoding `expected_content` strings, `verify()` enforces schema invariants:
- **`expected_headers`**: Ensures the CSV schema is correct (e.g., `["Name", "Score", "Date"]`).
- **`expected_exit_code`**: Ensures Python scripts exit cleanly (code 0).
- **`expected_count`**: Ensures grep returns exactly the expected number of matches.
- **Cryptographic Hash**: Ensures the file was not modified after the tool finished.

## Benchmark & The Unverified Baseline

The benchmark consists of 41 tasks across 4 categories. Every task is graded by a strict Python script that checks the physical state of the filesystem.

### The Baseline Proof (LLM-as-a-Judge)
To prove that deterministic verification is necessary, I added a `--baseline` mode. This runs the exact same tasks but uses an unverified LLM loop where the LLM evaluates its own success. 

```bash
verity bench --baseline
Result: In testing, the unverified LLM loop falsely claimed success on 1 task (it hallucinated that it had fixed a broken web regex) that the deterministic verifier correctly failed. This demonstrates that relying on an LLM to judge itself is unsafe.

Standard Benchmark (Deterministic Verification)
Latest Run (Groq openai/gpt-oss-120b, Gemini gemini-2.5-flash fallback)

Category	Tasks	Success Rate	Mean Tokens	Mean Latency	Replans
file_ops	10	100% (10/10)	0	720ms	5
csv_compute	10	70% (7/10)	0	12,587ms	7
web_extract	11	82% (9/11)	0	2,443ms	6
chains_3step	10	80% (8/10)	0	762ms	5
Overall	41	83% (34/41)	0	4,087ms	23
(Note: Mean tokens are 0 because the current Groq/Gemini fast tiers are not returning usage statistics for these specific JSON-mode calls. Latency is skewed by API rate-limiting and timeouts on failed replans.)

Trace Integrity and Replay
The trace log uses a hash chain to detect accidental modification or truncation. It is tamper-evident, not tamper-proof. An attacker with full write access to the log could recompute the hashes, but doing so would require modifying every subsequent event.

You can replay a recorded trace to re-verify the execution:

bash
verity replay traces/<trace_id>.jsonl
This re-runs the deterministic verify() functions against the immutable artifacts in .verity/blobs/. It does not re-execute side-effectful tools (http_fetch, run_python), as that would introduce non-determinism.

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
3. Run the benchmark
Run the standard deterministic benchmark:

bash
verity bench
Run the unverified baseline to see false positives:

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

Honest Limitations
Semantic truth is still an open problem. Structural verification (CSV headers, exit codes) catches structural hallucinations, but if an agent writes a CSV with the right headers and wrong numbers, verify() will pass it. Solving this requires advanced property-based testing, which is out of scope for this version.

No secure sandbox. run_python uses subprocess.run. It is not isolated against malicious code. Do not use it to execute untrusted LLM outputs without an external sandbox (e.g., gVisor, Docker).

Not built for scale. Traces are stored as raw JSONL, which is not suitable for highly concurrent workloads beyond ~10,000 events. A production deployment would require SQLite with WAL mode or an event store like Kafka.

LLM reliability. The benchmark measures the runtime's ability to enforce verification. It does not measure the LLM's ability to generate correct plans. If the LLM writes bad code, verify() will fail, and the replanner may exhaust its attempts.

Stack
Backend: Python 3.11, asyncio, pydantic v2, httpx

Frontend: React, Vite, TypeScript, React Flow, Recharts

LLM: Groq (primary), Gemini (fallback)

Built as a learning project to explore how autonomous agent runtimes can be rigorous, auditable, and deterministic.
