from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import numpy as np


@dataclass
class Bars:
    t: np.ndarray   # время открытия, мс
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray


@dataclass
class Vote:
    agent: str
    score: float = 0.0          # -1..+1 (аналитик: направление; страж: поддержка сделки)
    veto: bool = False
    reason: str = ""
    skipped: bool = False
    data: dict = field(default_factory=dict)


@dataclass
class Ctx:
    symbol: str
    bars: dict
    cfg: object
    price: float
    qv: float = 0.0
    btc: Optional[dict] = None
    side: int = 0                # +1 long, -1 short (после стадии аналитиков)
    plan: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)
    news: str = ""
    account: object = None
    entry: float = 0.0
    stop: float = 0.0
    entry_kind: str = "market"


@dataclass
class Signal:
    symbol: str
    side: int
    entry: float
    sl: float
    tp: float
    qty: float
    notional: float
    risk_usd: float
    leverage: float
    rr: float
    conf: float
    analyst_votes: list
    gate_votes: list
    stats: dict
    news: str
    ts: float = 0.0
    mode: str = "swing"
    kind: str = "market"
    expires: float = 0.0
    now_price: float = 0.0
    id: int = 0
    check_ts: float = 0.0
    chart: object = None
    tf: str = ""
