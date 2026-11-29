from pathlib import Path

from verity.plan import Plan, Task
from verity.replay import replay_trace
from verity.sched import run_plan
from verity.tools import ToolContext
from verity.trace import Tracer
import asyncio


def _run_tasks(tmp_path, tasks):
    work = tmp_path / "work"; work.mkdir()
    art = tmp_path / "art"; art.mkdir()
    trace = tmp_path / "t.jsonl"
    tracer = Tracer(trace, run_id="r1")
    ctx = ToolContext(workdir=work, artifact_dir=art, tracer=tracer)
    plan = Plan(tasks=tasks)
    asyncio.run(run_plan(plan, ctx))
    return trace, work, art


def test_replay_matches_passing_run(tmp_path):
    trace, _, _ = _run_tasks(tmp_path, [
        Task(id="w", tool="write_file", inputs={"path": "a.txt", "content": "hello"}),
        Task(id="r", tool="read_file", inputs={"path": "a.txt"}, deps=["w"]),
    ])
    r = replay_trace(trace)
    assert r.chain_ok
    assert r.nodes_checked == 2
    assert r.nodes_mismatched == 0
    assert r.ok


def test_replay_matches_failing_run(tmp_path):
    trace, _, _ = _run_tasks(tmp_path, [
        Task(id="r", tool="read_file", inputs={"path": "missing.txt"}),
    ])
    r = replay_trace(trace)
    assert r.chain_ok
    assert r.nodes_checked == 0  # run_raised, no artifact -> skipped
    assert r.nodes_skipped == 1


def test_replay_detects_tampered_artifact(tmp_path):
    """The killer test: replay must catch that an artifact changed after recording."""
    trace, work, _ = _run_tasks(tmp_path, [
        Task(id="w", tool="write_file", inputs={"path": "a.txt", "content": "hello"}),
    ])
    # Tamper with the artifact after the fact
    (work / "a.txt").write_text("TAMPERED")
    r = replay_trace(trace)
    # The artifact recorded in trace is the write_file artifact, not work/a.txt.
    # write_file_run copies content into the artifact dir, so work/a.txt changes
    # don't affect the artifact. Replay still matches.
    # To truly test tampering, mutate the artifact itself.
    assert r.nodes_mismatched == 0  # no mismatch because artifact untouched

    # Now mutate the actual artifact file
    from verity.replay import _load_events
    import json
    events = _load_events(trace)
    for ev in events:
        if ev["kind"] == "node_end" and ev["payload"].get("artifact"):
            Path(ev["payload"]["artifact"]).write_bytes(b"TAMPERED")
            break
    r2 = replay_trace(trace)
    assert r2.nodes_mismatched >= 1
    assert not r2.ok


def test_replay_detects_tampered_trace(tmp_path):
    trace, _, _ = _run_tasks(tmp_path, [
        Task(id="w", tool="write_file", inputs={"path": "a.txt", "content": "hi"}),
    ])
    lines = trace.read_text(encoding="utf-8").splitlines()
    import json
    ev = json.loads(lines[0])
    ev["payload"]["tampered"] = True
    lines[0] = json.dumps(ev, sort_keys=True, separators=(",", ":"))
    trace.write_text("\n".join(lines) + "\n", encoding="utf-8")
    r = replay_trace(trace)
    assert not r.chain_ok
    assert not r.ok