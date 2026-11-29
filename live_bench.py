import time
from pathlib import Path
from verity.bench import discover_tasks, run_task_with_replan, grade_task
from verity.tools import ToolContext
from verity.trace import Tracer

root = Path('bench/tasks')
out_dir = Path('bench/runs/live')
out_dir.mkdir(parents=True, exist_ok=True)
trace_path = out_dir / 'trace.jsonl'
if trace_path.exists(): trace_path.unlink()

tracer = Tracer(trace_path, run_id="live")
tasks = discover_tasks(root)
print(f"Streaming {len(tasks)} tasks live...")

for task in tasks:
    work = out_dir / "work" / task.id
    art = out_dir / "artifacts" / task.id
    work.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    ctx = ToolContext(workdir=work, artifact_dir=art, tracer=tracer)
    
    print(f"-> {task.id}")
    t_start = time.time()
    result, replans = run_task_with_replan(task, ctx)
    grader_ok, reason = grade_task(task, ctx, result, t_start, time.time())
    print(f"   {'PASS' if grader_ok else 'FAIL'}")

print("Done. Refresh the browser if it didn't update.")