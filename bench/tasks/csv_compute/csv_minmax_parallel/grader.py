def grade(ctx):
    for n in ("w1","w2","min","max"):
        if ctx.states.get(n) != "passed":
            return False, f"{n}: {ctx.states.get(n)}"
    return True, "ok"

