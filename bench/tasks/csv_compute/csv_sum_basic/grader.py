from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "d.csv"
    if not p.exists(): return False, "d.csv missing"
    if p.read_text(encoding="utf-8") != 'a,b,c\n1,10,x\n2,20,x\n3,30,y\n': return False, "csv content changed"
    if ctx.states.get("q") != "passed": return False, f"q: {ctx.states.get('q')}"
    return True, "ok"

