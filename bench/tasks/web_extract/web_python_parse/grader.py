from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "ids.txt"
    if not p.exists(): return False, "ids.txt missing"
    if p.read_text(encoding="utf-8") != "1,2,3": return False, "content wrong"
    for n in ("w","p","r"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"
