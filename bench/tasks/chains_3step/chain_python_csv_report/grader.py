from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "report.txt"
    if not p.exists(): return False, "report.txt missing"
    text = p.read_text(encoding="utf-8")
    if text.strip() != "x=1\ny=2\nz=3": return False, f"content: {text!r}"
    return (all(ctx.states.get(n)=="passed" for n in ("w","p","r")), f"states: {ctx.states}")

