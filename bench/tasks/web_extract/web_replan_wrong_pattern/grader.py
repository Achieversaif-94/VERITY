def grade(ctx):
    if ctx.states.get("g") != "passed":
        return False, f"g: {ctx.states.get('g')} (replan needed)"
    return True, "ok"

