from pathlib import Path
def grade(ctx):
    if ctx.states.get("r") != "passed":
        return False, f"r state: {ctx.states.get('r')} (replan needed)"
    if not (Path(ctx.workdir) / "missing.txt").exists():
        return False, "missing.txt not on disk"
    return True, "ok"

