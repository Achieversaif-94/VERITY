"""Runs one task. Emits trace events. Enforces budget. Never trusts output text."""
from __future__ import annotations

import hashlib
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .plan import Task
from .tools import REGISTRY, ToolContext
from .verify import Evidence, VerifyResult, validate

NodeState = Literal["pending", "running", "passed", "failed", "aborted"]


@dataclass
class ExecResult:
    state: NodeState
    evidence: Evidence | None
    verify: VerifyResult | None
    seconds: float
    tokens: int = 0


def execute_task(task: Task, ctx: ToolContext) -> ExecResult:
    tracer = ctx.tracer
    tracer.emit("node_start", node_id=task.id, tool=task.tool)
    t0 = time.monotonic()

    if task.tool not in REGISTRY:
        tracer.emit("node_end", node_id=task.id, state="failed", reason="unknown_tool")
        return ExecResult("failed", None, None, 0.0)

    try:
        ev = REGISTRY[task.tool]["run"](task.inputs, ctx, task.id)
    except Exception as e:
        elapsed = time.monotonic() - t0
        tracer.emit(
            "node_end", node_id=task.id, state="failed",
            reason=f"run_raised:{type(e).__name__}", seconds=elapsed,
        )
        return ExecResult("failed", None, None, elapsed)

    elapsed = time.monotonic() - t0
    if elapsed > task.budget.seconds:
        tracer.emit(
            "node_end", node_id=task.id, state="aborted",
            reason="budget_seconds", seconds=elapsed,
        )
        return ExecResult("aborted", ev, None, elapsed)

    # --- CONTENT-ADDRESSED STORAGE (CAS) ---
    # Copy the artifact to an immutable blob store so downstream nodes can't overwrite it.
    cas_dir = Path(".verity/blobs")
    cas_dir.mkdir(parents=True, exist_ok=True)
    cas_path = cas_dir / ev.artifact_sha256
    if not cas_path.exists():
        shutil.copy2(ev.artifact_path, cas_path)
    
    # Point the evidence to the immutable CAS path
    immutable_ev = Evidence(
        tool=ev.tool,
        artifact_path=str(cas_path),
        artifact_sha256=ev.artifact_sha256,
        schema_ok=ev.schema_ok,
        verify_passed=ev.verify_passed,
        produced_at_node=ev.produced_at_node,
        metadata=ev.metadata,
    )

    res = validate(immutable_ev, REGISTRY[task.tool]["verify"])
    state: NodeState = "passed" if res.verdict == "PASS" else "failed"
    
    tracer.emit(
        "node_end", node_id=task.id, state=state, reason=res.reason,
        seconds=elapsed, artifact=immutable_ev.artifact_path, sha=immutable_ev.artifact_sha256,
        metadata=immutable_ev.metadata,
    )
    return ExecResult(state, immutable_ev, res, elapsed)