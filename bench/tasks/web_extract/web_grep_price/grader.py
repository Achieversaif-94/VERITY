from pathlib import Path
def grade(ctx):
    if ctx.states.get("g") != "passed":
        return False, f"g: {ctx.states.get('g')}"
    return True, "ok"

