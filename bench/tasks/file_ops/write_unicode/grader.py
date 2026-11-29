from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "uni.txt"
    if not p.exists(): return False, "uni.txt missing"
    if p.read_text(encoding="utf-8") != "héllo 世界 ñ": return False, "unicode mismatch"
    if ctx.states.get("r") != "passed": return False, "r failed"
    return True, "ok"

