def grade(ctx):
    return (ctx.states.get("q") == "passed", f"q: {ctx.states.get('q')}")

