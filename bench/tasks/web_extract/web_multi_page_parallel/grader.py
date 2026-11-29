def grade(ctx):
    for n in ("wa","wb","ga","gb"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

