from pathlib import Path
def grade(ctx):
    for n in ("w","p","r"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)} (replan needed)"
    p = Path(ctx.workdir) / "out.txt"
    if not p.exists(): return False, "out.txt missing"
    if p.read_text(encoding="utf-8") != "30": return False, "sum wrong"
    return True, "ok"

