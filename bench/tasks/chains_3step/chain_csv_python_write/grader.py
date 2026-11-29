from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "sum.txt"
    if not p.exists(): return False, "sum.txt missing"
    if p.read_text(encoding="utf-8") != "60": return False, f"content: {p.read_text(encoding='utf-8')!r}"
    return (all(ctx.states.get(n)=="passed" for n in ("w","p","r")), f"states: {ctx.states}")

