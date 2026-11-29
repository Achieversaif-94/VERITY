from pathlib import Path
def grade(ctx):
    if ctx.states.get("g") != "passed":
        return False, f"g: {ctx.states.get('g')} (replan needed)"
    if not (Path(ctx.workdir) / "page.html").exists():
        return False, "page.html not created by replan"
    return True, "ok"

