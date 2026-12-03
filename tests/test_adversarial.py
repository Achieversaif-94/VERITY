"""Proves the non-negotiable invariant: a task cannot pass without valid evidence."""
import pytest
from pathlib import Path
from verity.tools import REGISTRY, ToolContext
from verity.trace import Tracer
from verity.verify import validate, Evidence


def _ctx(tmp_path):
    work = tmp_path / "work"; work.mkdir()
    art = tmp_path / "art"; art.mkdir()
    t = Tracer(tmp_path / "t.jsonl", run_id="adv")
    return ToolContext(workdir=work, artifact_dir=art, tracer=t), work


def test_adversarial_fake_file_content(tmp_path):
    """The LLM writes 'fake data' but the task expects 'true data'. verify() must fail."""
    ctx, _ = _ctx(tmp_path)
    task_inputs = {"path": "out.txt", "content": "fake data", "expected_content": "true data"}
    
    ev = REGISTRY["write_file"]["run"](task_inputs, ctx, "n1")
    res = validate(ev, REGISTRY["write_file"]["verify"])
    
    assert res.verdict == "FAIL"
    assert "content mismatch" in res.reason


def test_adversarial_fake_stdout(tmp_path):
    """The python script runs, but prints the wrong thing."""
    ctx, _ = _ctx(tmp_path)
    task_inputs = {"code": "print('fake success')", "expected_stdout_contains": "real success"}
    
    ev = REGISTRY["run_python"]["run"](task_inputs, ctx, "n1")
    res = validate(ev, REGISTRY["run_python"]["verify"])
    
    assert res.verdict == "FAIL"
    assert res.reason == "stdout_missing_substring"


def test_adversarial_tampered_artifact(tmp_path):
    """The tool wrote the right thing, but a malicious actor modified the artifact afterward."""
    ctx, _ = _ctx(tmp_path)
    task_inputs = {"path": "out.txt", "content": "true data", "expected_content": "true data"}
    
    ev = REGISTRY["write_file"]["run"](task_inputs, ctx, "n1")
    
    # Tamper with the artifact on disk
    Path(ev.artifact_path).write_bytes(b"malicious data")
    
    res = validate(ev, REGISTRY["write_file"]["verify"])
    assert res.verdict == "FAIL"
    assert res.reason == "artifact_hash_mismatch"


def test_adversarial_missing_evidence():
    """The agent claims success but produces no evidence at all."""
    res = validate(None, None)
    assert res.verdict == "FAIL"
    assert res.reason == "no_evidence"