from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "avg.txt"
    if not p.exists(): return False, "avg.txt missing"
    v = p.read_text(encoding="utf-8")
    if v != "85.0": return False, f"avg: {v!r}"
    for n in ("w","p","g","r"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

