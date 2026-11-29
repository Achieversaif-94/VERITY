def grade(ctx):
    return (ctx.states.get("g") == "passed", f"g: {ctx.states.get('g')}")

