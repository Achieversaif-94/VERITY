"""Deterministic replay of a trace.

Reads a JSONL trace, reconstructs Evidence for every node_end that recorded an
artifact, re-runs the tool's deterministic verify() against the on-disk artifact,
and asserts the recorded state matches the new verdict.

Does NOT re-execute side-effectful tools. replay re-verifies; it does not re-run.
That is the honest version of "deterministic replay" -- re-running http_fetch or
run_python would be flaky by definition.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .tools import REGISTRY
from .trace import verify_chain
from .verify import Evidence, validate


@dataclass
class ReplayMismatch:
    node_id: str
    recorded_state: str
    recorded_reason: str
    replay_verdict: str
    replay_reason: str


@dataclass
class ReplayResult:
    chain_ok: bool
    chain_message: str
    total_events: int
    nodes_checked: int
    nodes_matched: int
    nodes_mismatched: int
    nodes_skipped: int
    mismatches: list[ReplayMismatch] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.chain_ok and self.nodes_mismatched == 0


def _load_events(trace_path: Path) -> list[dict]:
    events: list[dict] = []
    for raw in trace_path.read_text(encoding="utf-8").splitlines():
        if raw.strip():
            events.append(json.loads(raw))
    return events


def replay_trace(trace_path: Path) -> ReplayResult:
    chain_ok, chain_msg = verify_chain(trace_path)
    events = _load_events(trace_path)

    tool_for: dict[str, str] = {}
    for ev in events:
        if ev["kind"] == "node_start" and ev.get("node_id"):
            tool_for[ev["node_id"]] = ev["payload"]["tool"]

    checked = 0
    matched = 0
    skipped = 0
    mismatches: list[ReplayMismatch] = []

    for ev in events:
        if ev["kind"] != "node_end":
            continue
        node_id = ev["node_id"]
        p = ev["payload"]
        state = p.get("state")
        artifact = p.get("artifact")
        sha = p.get("sha")
        metadata = p.get("metadata", {}) or {}

        if not artifact or not sha:
            skipped += 1
            continue
        tool = tool_for.get(node_id)
        if tool not in REGISTRY:
            skipped += 1
            continue

        ev_obj = Evidence(
            tool=tool,
            artifact_path=artifact,
            artifact_sha256=sha,
            schema_ok=True,
            verify_passed=(state == "passed"),
            produced_at_node=node_id,
            metadata=metadata,
        )
        res = validate(ev_obj, REGISTRY[tool]["verify"])
        checked += 1

        expected_pass = state == "passed"
        actual_pass = res.verdict == "PASS"
        if expected_pass == actual_pass:
            matched += 1
        else:
            mismatches.append(ReplayMismatch(
                node_id=node_id,
                recorded_state=state or "?",
                recorded_reason=p.get("reason", ""),
                replay_verdict=res.verdict,
                replay_reason=res.reason,
            ))

    return ReplayResult(
        chain_ok=chain_ok,
        chain_message=chain_msg,
        total_events=len(events),
        nodes_checked=checked,
        nodes_matched=matched,
        nodes_mismatched=len(mismatches),
        nodes_skipped=skipped,
        mismatches=mismatches,
    )


def replay_summary(r: ReplayResult) -> str:
    lines = [
        f"trace chain: {r.chain_message}",
        f"events: {r.total_events}",
        f"nodes checked: {r.nodes_checked} (skipped {r.nodes_skipped}, no artifact)",
        f"matched: {r.nodes_matched}",
        f"mismatched: {r.nodes_mismatched}",
    ]
    if r.mismatches:
        lines.append("")
        lines.append("MISMATCHES:")
        for m in r.mismatches:
            lines.append(
                f"  {m.node_id}: recorded={m.recorded_state}({m.recorded_reason}) "
                f"replay={m.replay_verdict}({m.replay_reason})"
            )
    lines.append("")
    lines.append("REPLAY OK" if r.ok else "REPLAY FAILED")
    return "\n".join(lines)