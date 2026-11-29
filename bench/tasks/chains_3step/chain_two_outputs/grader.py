from pathlib import Path
def grade(ctx):
    for f in ("o1.txt","o2.txt"):
        if not (Path(ctx.workdir) / f).exists(): return False, f"{f} missing"
    for n in ("w","r","p","g1","g2"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

