from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "out.txt"
    if not p.exists(): return False, "out.txt missing"
    if p.read_text(encoding="utf-8") != "6": return False, f"value: {p.read_text(encoding='utf-8')!r}"
    for n in ("w","p","r"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

