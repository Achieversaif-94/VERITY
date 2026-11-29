from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "count.txt"
    if not p.exists(): return False, "count.txt missing"
    if p.read_text(encoding="utf-8") != "3": return False, "count wrong"
    for n in ("w","g","p","r"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

