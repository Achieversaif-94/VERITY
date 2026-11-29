from pathlib import Path
def grade(ctx):
    if not (Path(ctx.workdir) / "log.txt").exists(): return False, "log.txt missing"
    if ctx.states.get("g") != "passed": return False, f"grep failed: {ctx.states.get('g')}"
    return True, "ok"

