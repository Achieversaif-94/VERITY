from pathlib import Path
def grade(ctx):
    if ctx.states.get("q") != "passed":
        return False, f"q: {ctx.states.get('q')} (replan needed)"
    p = Path(ctx.workdir) / "d.csv"
    if not p.exists(): return False, "d.csv not created by replan"
    return True, "ok"

