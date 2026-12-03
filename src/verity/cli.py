"""verity CLI.

  verity run     task.yaml [--budget 50k] [--watch] [--strict]
  verity bench   [--root bench/tasks] [--out bench/runs] [--strict]
  verity replay  traces/<id>.jsonl
  verity metrics traces/<id>.jsonl
  verity serve   --trace <id>.jsonl
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path

import yaml

from .bench import render_markdown, run_bench
from .plan import Budget, Plan
from .replay import replay_summary, replay_trace
from .sched import run_plan
from .serve import serve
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

    for t in plan.tasks:
        if t.budget.tokens >= 50_000:
            t.budget = budget

    print(f"run {run_id}  plan {len(plan.tasks)} nodes  trace {trace_path}")
    if args.strict:
        print("🚨 STRICT MODE: LLM replanning disabled. Any failure aborts the run.")
    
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

    if args.strict:
        print("🚨 STRICT MODE: Replanning disabled for benchmark.")
    
    max_replans = 0 if args.strict else 3
    s = run_bench(roots, out, max_replans=max_replans, baseline=args.baseline, on_progress=_log)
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


def cmd_metrics(args: argparse.Namespace) -> int:
    trace = Path(args.trace)
    if not trace.exists():
        print(f"error: {trace} not found", file=sys.stderr)
        return 2
    
    tokens_in = 0
    tokens_out = 0
    node_states = Counter()
    replans = 0
    total_latency = 0.0
    events_count = 0

    with trace.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            ev = json.loads(line)
            events_count += 1
            kind = ev.get("kind")
            payload = ev.get("payload", {})
            
            if kind == "llm_call":
                tokens_in += payload.get("prompt_tokens", 0)
                tokens_out += payload.get("completion_tokens", 0)
            elif kind == "node_end":
                node_states[payload.get("state", "unknown")] += 1
                total_latency += payload.get("seconds", 0.0)
            elif kind == "replan":
                replans += 1

    total_tokens = tokens_in + tokens_out
    total_nodes = sum(node_states.values())
    passed = node_states.get("passed", 0)
    failed = node_states.get("failed", 0)
    pass_rate = (passed / total_nodes * 100) if total_nodes > 0 else 0

    print(f"📊 METRICS FOR: {trace.name}")
    print("=" * 40)
    print(f"Events Logged:  {events_count}")
    print(f"Nodes Executed: {total_nodes}")
    print(f"  ✅ Passed:    {passed}")
    print(f"  ❌ Failed:    {failed}")
    print(f"  🚨 Aborted:   {node_states.get('aborted', 0)}")
    print(f"Node Pass Rate: {pass_rate:.1f}%")
    print("-" * 40)
    print(f"LLM Replans:    {replans}")
    print(f"Tokens In:      {tokens_in:,}")
    print(f"Tokens Out:     {tokens_out:,}")
    print(f"Total Tokens:   {total_tokens:,}")
    print(f"Tool Latency:   {total_latency:.2f}s")
    print("=" * 40)
    
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="verity")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="run a task.yaml")
    p_run.add_argument("task_yaml")
    p_run.add_argument("--budget", default="50k")
    p_run.add_argument("--watch", action="store_true")
    p_run.add_argument("--strict", action="store_true", help="Disable LLM replanning")
    p_run.add_argument("--out", default="traces")
    p_run.set_defaults(func=cmd_run)

    p_bench = sub.add_parser("bench", help="run the benchmark")
    p_bench.add_argument("--root", default="bench/tasks")
    p_bench.add_argument("--out", default="bench/runs")
    p_bench.add_argument("--strict", action="store_true", help="Disable LLM replanning")
    p_bench.add_argument("--baseline", action="store_true", help="Run unverified LLM baseline to measure false positives")
    p_bench.set_defaults(func=cmd_bench)

    p_replay = sub.add_parser("replay", help="replay a recorded trace")
    p_replay.add_argument("trace")
    p_replay.set_defaults(func=cmd_replay)

    p_metrics = sub.add_parser("metrics", help="show metrics for a trace file")
    p_metrics.add_argument("trace")
    p_metrics.set_defaults(func=cmd_metrics)

    p_serve = sub.add_parser("serve", help="serve the console")
    p_serve.add_argument("--trace", required=True)
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.set_defaults(func=lambda a: (serve(Path(a.trace), a.port) or 0))

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())