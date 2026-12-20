from dataclasses import dataclass
import random
from math import exp, log

@dataclass(frozen=True)
class ScenarioSummary:
    simulations: int
    horizon_bars: int
    up_fraction: float
    down_fraction: float
    median_return: float
    p05_return: float
    p95_return: float
    method: str = "historical bootstrap of log returns"

def time_machine(closes: list[float], horizon_bars: int = 12,
                 simulations: int = 5000, seed: int = 7) -> ScenarioSummary:
    """Bootstrap historical log returns. Descriptive scenario analysis, not prediction."""
    if len(closes) < 30 or any(x <= 0 for x in closes):
        raise ValueError("Need at least 30 positive historical closes")
    if horizon_bars < 1 or simulations < 100:
        raise ValueError("horizon_bars must be positive and simulations >= 100")
    returns = [log(closes[i]/closes[i-1]) for i in range(1, len(closes))]
    rng = random.Random(seed)
    outcomes = []
    for _ in range(simulations):
        cumulative = sum(rng.choice(returns) for _ in range(horizon_bars))
        outcomes.append(exp(cumulative)-1)
    outcomes.sort()
    up = sum(x > 0 for x in outcomes)/simulations
    down = sum(x < 0 for x in outcomes)/simulations
    def quantile(q): return outcomes[min(simulations-1, int(q*(simulations-1)))]
    return ScenarioSummary(simulations, horizon_bars, up, down,
                           quantile(.5), quantile(.05), quantile(.95))
