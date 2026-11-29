from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "upper.txt"
    if not p.exists(): return False, "upper.txt missing"
    if p.read_text(encoding="utf-8") != "HELLO": return False, "not uppercased"
    for n in ("w","r1","p","r2","g"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

