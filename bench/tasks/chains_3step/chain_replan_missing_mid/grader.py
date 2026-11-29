from pathlib import Path
def grade(ctx):
    for n in ("w","r","g"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)} (replan needed)"
    if not (Path(ctx.workdir) / "b.txt").exists():
        return False, "b.txt not created"
    return True, "ok"

