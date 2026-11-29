from pathlib import Path
def grade(ctx):
    if not ctx.states: return False, "empty plan"
    if not all(s == "passed" for s in ctx.states.values()):
        return False, f"some nodes not passed: {ctx.states} (replan needed)"
    if not (Path(ctx.workdir) / "log.txt").exists():
        return False, "log.txt missing"
    return True, "ok"

