"""verity CLI.

  verity run     task.yaml [--budget 50k] [--watch]
  verity bench   [--root bench/tasks] [--out bench/runs]
  verity replay  traces/<id>.jsonl
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

import yaml

from .bench import render_markdown, run_bench
from .plan import Budget, Plan
from .replay import replay_summary, replay_trace
from .serve import serve
from .sched import run_plan
from .tools import ToolContext
from .trace import Tracer, verify_chain


def _parse_budget(s: str) -> Budget:
    s = s.strip().lower()
    if s.endswith("k"):
        return Budget(tokens=int(float(s[:-1]) * 1000))
    return Budget(tokens=int(float(s)))


class _PrintingTracer(Tracer):
    """Tracer that also prints node events to stdout (for --watch)."""

    def emit(self, kind, node_id=None, **payload):
        ev = super().emit(kind, node_id=node_id, **payload)
        if kind == "node_start":
            print(f"  -> {node_id} ({payload.get('tool')})")
        elif kind == "node_end":
            state = payload.get("state", "?")
            reason = payload.get("reason", "")
            secs = payload.get("seconds", 0.0)
            print(f"  <- {node_id}: {state} ({reason}) {secs*1000:.0f}ms")
        return ev


def cmd_run(args: argparse.Namespace) -> int:
    task_yaml = Path(args.task_yaml)
    if not task_yaml.exists():
        print(f"error: {task_yaml} not found", file=sys.stderr)
        return 2
    cfg = yaml.safe_load(task_yaml.read_text(encoding="utf-8"))
    plan = Plan.model_validate({"tasks": cfg["tasks"]})
    budget = _parse_budget(args.budget) if args.budget else Budget()

    run_id = time.strftime("%Y%m%d-%H%M%S")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / f"{run_id}.jsonl"
    work = out_dir / f"{run_id}-work"
    art = out_dir / f"{run_id}-artifacts"
    work.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)

    tracer_cls = _PrintingTracer if args.watch else Tracer
    tracer = tracer_cls(trace_path, run_id=run_id)
    ctx = ToolContext(workdir=work, artifact_dir=art, tracer=tracer)

    # Apply the run-level budget cap to every node without its own budget set.
    for t in plan.tasks:
        if t.budget.tokens >= 50_000:
            t.budget = budget

    print(f"run {run_id}  plan {len(plan.tasks)} nodes  trace {trace_path}")
    result = asyncio.run(run_plan(plan, ctx))

    passed = sum(1 for s in result.states.values() if s == "passed")
    failed = sum(1 for s in result.states.values() if s == "failed")
    aborted = sum(1 for s in result.states.values() if s == "aborted")
    print()
    print(f"passed {passed}  failed {failed}  aborted {aborted}")
    ok, msg = verify_chain(trace_path)
    print(f"trace: {msg}")
    return 0 if failed == 0 and aborted == 0 else 1


def cmd_bench(args: argparse.Namespace) -> int:
    roots = [Path(args.root)]
    out = Path(args.out)

    def _log(i, n, tid, ok):
        print(f"[{i}/{n}] {tid}: {'PASS' if ok else 'FAIL'}")

    s = run_bench(roots, out, on_progress=_log)
    print()
    print(render_markdown(s))
    print(f"trace: {s.trace_path}")
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    trace = Path(args.trace)
    if not trace.exists():
        print(f"error: {trace} not found", file=sys.stderr)
        return 2
    result = replay_trace(trace)
    print(replay_summary(result))
    return 0 if result.ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="verity")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="run a task.yaml")
    p_run.add_argument("task_yaml")
    p_run.add_argument("--budget", default="50k")
    p_run.add_argument("--watch", action="store_true")
    p_run.add_argument("--out", default="traces")
    p_run.set_defaults(func=cmd_run)

    p_bench = sub.add_parser("bench", help="run the benchmark")
    p_bench.add_argument("--root", default="bench/tasks")
    p_bench.add_argument("--out", default="bench/runs")
    p_bench.set_defaults(func=cmd_bench)

    p_replay = sub.add_parser("replay", help="replay a recorded trace")
    p_replay.add_argument("trace")
    p_replay.set_defaults(func=cmd_replay)

    p_serve = sub.add_parser("serve", help="serve the console")
    p_serve.add_argument("--trace", required=True)
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.set_defaults(func=lambda a: (serve(Path(a.trace), a.port) or 0))

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())