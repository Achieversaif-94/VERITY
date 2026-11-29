def grade(ctx):
    if ctx.states.get("h") != "passed":
        return False, f"h: {ctx.states.get('h')}"
    return True, "ok"

