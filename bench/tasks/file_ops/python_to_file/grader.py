from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "calc.txt"
    if not p.exists(): return False, "calc.txt missing"
    if p.read_text(encoding="utf-8") != "14": return False, f"content: {p.read_text(encoding='utf-8')!r}"
    if ctx.states.get("p") != "passed": return False, "p failed"
    return True, "ok"

