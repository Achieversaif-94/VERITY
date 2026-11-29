from pathlib import Path
def grade(ctx):
    p = Path(ctx.workdir) / "vals.txt"
    if not p.exists(): return False, "vals.txt missing"
    lines = p.read_text(encoding="utf-8").strip().split("\n")
    if lines != ["10","20","30"]: return False, f"content: {lines}"
    return (ctx.states.get("g") == "passed", f"g: {ctx.states.get('g')}")

