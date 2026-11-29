from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "out.txt"
    if not p.exists(): return False, "out.txt missing"
    if p.read_text(encoding="utf-8") != "VERITY_OK": return False, "content mismatch"
    if ctx.states.get("p") != "passed": return False, f"p: {ctx.states.get('p')}"
    return True, "ok"

