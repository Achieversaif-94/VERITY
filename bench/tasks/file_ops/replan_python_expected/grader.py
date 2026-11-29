def grade(ctx):
    if ctx.states.get("p") != "passed":
        return False, f"p state: {ctx.states.get('p')} (replan needed)"
    return True, "ok"

