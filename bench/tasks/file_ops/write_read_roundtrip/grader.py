from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "out.txt"
    if not p.exists(): return False, "out.txt missing"
    if p.read_text(encoding="utf-8") != "hello verity": return False, "content mismatch"
    if ctx.states.get("w") != "passed": return False, f"w: {ctx.states.get('w')}"
    if ctx.states.get("r") != "passed": return False, f"r: {ctx.states.get('r')}"
    return True, "ok"

