class Agent:
    name = "agent"
    role = ""
    weight = 1.0
    critical = False     # если критичный агент не работает, сигналы блокируются (fail-closed)

    async def analyze(self, ctx):
        raise NotImplementedError
