import json

from verity.trace import Tracer, verify_chain


def test_chain_valid(tmp_path):
    p = tmp_path / "t.jsonl"
    t = Tracer(p, run_id="r1")
    t.emit("run_start")
    t.emit("node_run", node_id="a", tool="read_file")
    t.emit("node_verify", node_id="a", verdict="PASS")
    ok, msg = verify_chain(p)
    assert ok, msg
    assert len(p.read_text().splitlines()) == 3


def test_tamper_detected(tmp_path):
    p = tmp_path / "t.jsonl"
    t = Tracer(p, run_id="r1")
    t.emit("a")
    t.emit("b")
    lines = p.read_text().splitlines()
    ev = json.loads(lines[1])
    ev["payload"] = {"tampered": True}
    lines[1] = json.dumps(ev, sort_keys=True, separators=(",", ":"))
    p.write_text("\n".join(lines) + "\n")
    ok, msg = verify_chain(p)
    assert not ok
    assert "hash mismatch" in msg


def test_resume_chain(tmp_path):
    p = tmp_path / "t.jsonl"
    t = Tracer(p, run_id="r1")
    t.emit("a")
    t.emit("b")
    t2 = Tracer(p, run_id="r1")
    assert t2._seq == 2
    t2.emit("c")
    ok, msg = verify_chain(p)
    assert ok, msg
import asyncio
from pathlib import Path

from verity.plan import Plan, Task
from verity.sched import run_plan
from verity.tools import ToolContext
from verity.trace import Tracer, verify_chain


def test_parallel_branches_keep_chain_intact(tmp_path):
    """Regression for the trace-corruption bug: 8 parallel writers must not corrupt seq."""
    work = tmp_path / "work"; work.mkdir()
    art = tmp_path / "art"; art.mkdir()
    trace = tmp_path / "t.jsonl"
    tracer = Tracer(trace, run_id="r1")
    ctx = ToolContext(workdir=work, artifact_dir=art, tracer=tracer)

    tasks = [Task(id=f"w{i}", tool="write_file",
                  inputs={"path": f"f{i}.txt", "content": f"c{i}"}) for i in range(8)]
    plan = Plan(tasks=tasks)
    result = asyncio.run(run_plan(plan, ctx))

    assert all(s == "passed" for s in result.states.values())
    ok, msg = verify_chain(trace)
    assert ok, f"trace chain broken: {msg}"


def test_parallel_branches_keep_chain_intact(tmp_path):
    """Regression: parallel branches must not corrupt trace seq/prev_hash."""
    import asyncio
    from verity.plan import Plan, Task
    from verity.sched import run_plan
    from verity.tools import ToolContext
    from verity.trace import Tracer, verify_chain

    work = tmp_path / "work"; work.mkdir()
    art = tmp_path / "art"; art.mkdir()
    trace = tmp_path / "t.jsonl"
    tracer = Tracer(trace, run_id="r1")
    ctx = ToolContext(workdir=work, artifact_dir=art, tracer=tracer)

    tasks = [Task(id=f"w{i}", tool="write_file",
                  inputs={"path": f"f{i}.txt", "content": f"c{i}"}) for i in range(8)]
    result = asyncio.run(run_plan(Plan(tasks=tasks), ctx))
    assert all(s == "passed" for s in result.states.values())
    ok, msg = verify_chain(trace)
    assert ok, f"trace chain broken: {msg}"
