# VERITY — Verifiable Execution Runtime for AI Agents

> **Stop trusting your agents. Verify them.**

Most autonomous AI agent frameworks operate on implicit trust: an LLM runs a task, generates a natural language summary, and the orchestrator flags the state as completed. When models hallucinate, drop edge cases, or fail silently, the failure only surfaces downstream.

VERITY eliminates probabilistic execution reporting by enforcing a strict runtime invariant:

$$\text{Task State} \to \text{PASSED} \iff \text{verify}(\text{Contract}, \text{Evidence}) == \text{True}$$

Raw LLM responses are never accepted as proof of execution. A task can only pass if its physical runtime output yields an `Evidence` payload that satisfies a deterministic, tool-level verification predicate. If an artifact hash mismatches, an exit code is non-zero, or an output schema fails validation, the task fails immediately.

---

## The Verification Contract

To prevent circular logic—where an LLM validates its own hallucinations—VERITY decouples **intent** from **verification**:

1. **Task Contracts**: Each task in the Directed Acyclic Graph (DAG) defines explicit post-conditions (expected exit codes, target file paths, cryptographic checksums, regex patterns, or schema assertions).
2. **Tool Execution**: Tools emit an immutable `Evidence` record containing physical disk artifacts, stdout/stderr buffers, runtime duration, and SHA-256 hashes of generated files.
3. **Deterministic Evaluation**: `verify.py` evaluates the `Evidence` strictly against the contract via pure Python predicates. The LLM never touches the evaluation boundary.

---

## System Architecture

                   [ Goal / Specification ]
                               │
                               ▼
                     [ Planner (plan.py) ]
                 Emits statically checked DAG
                               │
                               ▼
                    [ Scheduler (sched.py) ]
               Topological async task dispatcher
                               │
                               ▼
                    [ Executor (exec.py) ]
             Runs tools under time/token bounds
                               │
                               ▼
                    [ Verifier (verify.py) ]
              Evaluates physical disk artifacts
                               │
               ┌───────────────┴───────────────┐
               ▼                               ▼
           [ PASS ]                         [ FAIL ]
               │                               │
               ▼                               ▼
      [ Tracer (trace.py) ]          [ Replanner (replan.py) ]
  Appends SHA-256 chained event       Computes minimal DAG diff
                                     (preserves completed nodes)

### Module Breakdown

| Module | Role | Core Responsibility |
| :--- | :--- | :--- |
| `plan.py` | **Planner** | Generates a strictly typed DAG from user prompts; rejects cycles, unreachable nodes, and invalid dependencies before dispatch. |
| `tools.py` | **Tool Registry** | Defines 6 core tools (`read_file`, `write_file`, `run_python`, `grep`, `csv_query`, `http_fetch`) with explicit JSON schemas and validation hooks. |
| `sched.py` | **Scheduler** | Computes topological order and dispatches independent task branches concurrently using `asyncio`. |
| `exec.py` | **Executor** | Sandboxes execution variables, monitors subprocess runtimes, and enforces token/latency budgets. |
| `verify.py` | **Verifier** | Inspects physical file system artifacts, computes cryptographic hashes, and executes assertion checks. |
| `replan.py` | **Replanner** | Invoked on task failure. Prompts the model strictly for a graph delta (`add`, `remove`, `modify`), preserving completed branch state. |
| `trace.py` | **Tracer** | Writes an append-only JSONL log where every record is cryptographically linked to the previous state. |
| `serve.py` / `web/` | **Observer** | FastAPI/SSE backend paired with a React console for real-time telemetry and timeline scrubbing. |

---

## Cryptographic Trace Integrity

Every state mutation, task dispatch, and verification verdict is committed to an append-only, tamper-evident JSONL audit ledger. 

Records are chained via SHA-256:

$$H_0 = \text{SHA-256}(\text{"GENESIS"} \mathbin{\Vert} T_{\text{start}})$$

$$H_i = \text{SHA-256}(H_{i-1} \mathbin{\Vert} \text{EventPayload}_i)$$

If an attacker or corrupted process alters an intermediate execution record, edits a generated artifact on disk, or mutates a historical state transition, the cryptographic link breaks instantly during replay verification.

```bash
# Verify log integrity and re-validate saved artifacts against state
verity replay traces/20261130-120000.jsonl
The Web Console (web/) provides a frame-accurate scrubber: drag the timeline to inspect the state of the dependency graph, intermediate token consumption, and artifact SHA-256 digests at any execution millisecond.Benchmark ResultsVERITY is evaluated using a deterministic benchmark harness consisting of 40 multi-stage tasks across 4 core domains. Grading is performed by isolated test runners inspecting physical artifacts on disk—not via LLM-as-a-judge.Harness Configuration: Primary = Groq (llama-3.3-70b-versatile), Fallback = Gemini 1.5 Flash.CategoryTasksSuccess RateMean TokensMean LatencyReplansfile_ops1090% (9/10)372772 ms5csv_compute1090% (9/10)6681,242 ms6web_extract1090% (9/10)61814,005 ms*6chains_3step1080% (8/10)366668 ms4Composite4087.5% (35/40)5064,172 ms21*web_extract latency reflects external HTTP network transit and API fallback throttling during complex replanning. Native tool runtime is <100ms.To reproduce the benchmark:Bashpython -m verity.bench --tasks bench/tasks/ --concurrency 4
Quickstart1. Environment SetupBash# Clone and enter repo
git clone [https://github.com/yourusername/verity.git](https://github.com/yourusername/verity.git)
cd verity

# Create and activate virtual environment
python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install editable package with dev dependencies
pip install -e .
2. Configure API KeysBashcp .env.example .env
Add your provider keys to .env:Code snippetGROQ_API_KEY="gsk_..."
GEMINI_API_KEY="AIzaSy..."
VERITY_ENV="development"
3. Run a TaskExecute a standalone task definition and watch the DAG resolve live:Bashverity run bench/tasks/file_ops/write_read_roundtrip/task.yaml --watch
4. Launch the Telemetry ConsoleBash# Build frontend assets
cd web
npm install
npm run build
cd ..

# Start the SSE telemetry server
verity serve --trace bench/runs/live/trace.jsonl --port 8010
Navigate to http://localhost:8010 to view the execution graph and replay slider.CLI ReferenceCommandArgumentsDescriptionverity run<task.yaml> [--watch]Executes a task specification through the full Plan-Execute-Verify cycle.verity bench[--suite <dir>] [--output <path>]Runs the automated benchmark harness across standardized evaluation tasks.verity replay<trace.jsonl> [--strict]Audits a trace ledger, validating all hash linkages and checking disk artifacts.verity serve[--trace <path>] [--port <int>]Serves the SSE backend and web visualizer console.Architectural Constraints & Threat ModelSide-Effect Replay: verity replay validates trace integrity and verifies static disk artifacts produced during the run. It does not re-execute live HTTP requests or non-idempotent scripts during replay.Execution Sandboxing: By default, run_python operates via local subprocess execution with restricted timeouts and working directories. It is intended for development and trusted pipelines. Production workloads processing arbitrary user prompts should bind execution to a containerized sandbox (Docker or gVisor).Storage Boundaries: The default trace.py implementation outputs to raw JSONL. This is optimized for auditability up to ~100,000 events per session. Enterprise scale workloads require piping events into an indexed datastore.Model Planning Ceiling: The verification envelope prevents bad code from passing; it cannot force a low-capability model to formulate a mathematically correct plan if its fundamental reasoning fails the task boundary.Tech Stack & Anti-ScopeRuntime: Python 3.11+, asyncio, Pydantic v2, httpxTelemetry Dashboard: React, Vite, TypeScript, Tailwind CSS, React Flow, RechartsLLM Layer: Groq (llama-3.3-70b-versatile), Google Gemini API (gemini-1.5-flash)Deliberate Anti-ScopeNo Vector Databases: VERITY verifies execution state, not semantic retrieval.No Multi-Agent Chat Gossip: Nodes communicate exclusively through typed inputs, outputs, and artifact paths—not unconstrained natural language conversations.No Heavy Infrastructure Requirements: Runs out of the box with zero external database daemons or GPU clusters.
