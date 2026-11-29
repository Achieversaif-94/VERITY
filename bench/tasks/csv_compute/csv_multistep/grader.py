def grade(ctx):
    for n in ("w","s","m"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

