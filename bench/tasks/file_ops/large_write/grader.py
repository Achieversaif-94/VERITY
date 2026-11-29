from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "big.txt"
    if not p.exists(): return False, "big.txt missing"
    data = p.read_text(encoding="utf-8")
    if len(data) != 5000: return False, f"length {len(data)} != 5000"
    if set(data) != {"x"}: return False, "not all x"
    if ctx.states.get("r") != "passed": return False, "r failed"
    return True, "ok"

