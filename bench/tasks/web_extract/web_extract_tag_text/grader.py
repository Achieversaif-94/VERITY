from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "texts.txt"
    if not p.exists(): return False, "texts.txt missing"
    if p.read_text(encoding="utf-8") != "alpha|beta|gamma": return False, "content wrong"
    return (ctx.states.get("r") == "passed", "r failed")
