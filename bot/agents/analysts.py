from .base import Agent
from ..models import Vote
from .. import strategy as S


def _last(fn, bars):
    return float(fn(bars)[-1])


class TrendAgent(Agent):
    name = "Тренд"
    role = "EMA 20/50/200: куда направлен тренд"
    weight = 1.0

    async def analyze(self, ctx):
        s = _last(S.trend_series, ctx.bars[ctx.cfg.tf])
        return Vote(self.name, s, reason=f"EMA-стек {s:+.2f}")


class MomentumAgent(Agent):
    name = "Импульс"
    role = "RSI + MACD, отсев перекупленности"
    weight = 0.8

    async def analyze(self, ctx):
        s = _last(S.momentum_series, ctx.bars[ctx.cfg.tf])
        return Vote(self.name, s, reason=f"RSI/MACD {s:+.2f}")


class StructureAgent(Agent):
    name = "Структура"
    role = "Пробои и положение в канале 20 баров"
    weight = 0.8

    async def analyze(self, ctx):
        s = _last(S.structure_series, ctx.bars[ctx.cfg.tf])
        return Vote(self.name, s, reason=f"канал/пробой {s:+.2f}")


class VolumeAgent(Agent):
    name = "Объём"
    role = "Подтверждение движения объёмом"
    weight = 0.5

    async def analyze(self, ctx):
        s = _last(S.volume_series, ctx.bars[ctx.cfg.tf])
        return Vote(self.name, s, reason=f"объём {s:+.2f}")


class CandleAgent(Agent):
    name = "Свечи"
    role = "Свечные паттерны: молот, поглощение, звёзды, три солдата/вороны"
    weight = 0.6

    async def analyze(self, ctx):
        b = ctx.bars[ctx.cfg.tf]
        s = _last(S.candles_series, b)
        return Vote(self.name, s, reason=f"{S.candle_name(b) or 'нет паттерна'} {s:+.2f}")


class MultiTimeframeAgent(Agent):
    name = "Старший ТФ"
    role = "Тренд на старшем таймфрейме"
    weight = 1.0

    async def analyze(self, ctx):
        s = _last(S.trend_series, ctx.bars[ctx.cfg.htf])
        return Vote(self.name, s, reason=f"{ctx.cfg.htf}: {s:+.2f}")
