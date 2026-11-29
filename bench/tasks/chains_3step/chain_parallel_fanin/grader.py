from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "merged.txt"
    if not p.exists(): return False, "merged.txt missing"
    if p.read_text(encoding="utf-8") != "ABC": return False, f"content: {p.read_text(encoding='utf-8')!r}"
    return (all(ctx.states.get(n)=="passed" for n in ("w1","w2","w3","p","r")), f"states: {ctx.states}")

