from pathlib import Path
def grade(ctx):
    a = Path(ctx.workdir) / "a.txt"; b = Path(ctx.workdir) / "b.txt"
    if not a.exists() or not b.exists(): return False, "files missing"
    if a.read_text(encoding="utf-8") != "alpha": return False, "a content"
    if b.read_text(encoding="utf-8") != "beta": return False, "b content"
    for nid in ("w1", "w2", "r1", "r2"):
        if ctx.states.get(nid) != "passed": return False, f"{nid}: {ctx.states.get(nid)}"
    return True, "ok"

