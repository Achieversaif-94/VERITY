from pathlib import Path
def grade(ctx):
    a = Path(ctx.workdir) / "a.txt"; b = Path(ctx.workdir) / "b.txt"
    if not a.exists() or not b.exists(): return False, "files missing"
    if a.read_text(encoding="utf-8") != "stage1": return False, "a content"
    if b.read_text(encoding="utf-8") != "stage2": return False, "b content"
    for n in ("w1","r1","w2"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

