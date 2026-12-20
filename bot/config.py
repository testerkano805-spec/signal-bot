import os
from dataclasses import dataclass, replace

TF_SECONDS = {"1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}


def _load_env(path=".env"):
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def _e(name, default):
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return type(default)(raw)


@dataclass
class Config:
    telegram_token: str = ""
    chat_id: str = ""
    balance: float = 1000.0
    risk_pct: float = 1.0
    max_leverage: float = 5.0
    min_rr: float = 1.8
    top_n: int = 60
    min_quote_volume: float = 20_000_000.0
    scan_interval: int = 300
    tf: str = "1h"
    htf: str = "4h"
    entry_threshold: float = 0.35
    min_confidence: float = 70.0
    max_open: int = 5
    cooldown_h: float = 6.0
    daily_cap: int = 10
    max_per_cycle: int = 3
    sl_atr: float = 1.5
    tp_atr: float = 3.5
    max_hold: int = 48          # баров удержания в бэктесте и до "истечения" сигнала
    fee: float = 0.001          # комиссия за сторону (0.1%)
    bt_min_trades: int = 15
    bt_min_pf: float = 1.1
    agent_timeout: float = 25.0
    api_base: str = "https://data-api.binance.vision"
    db_path: str = "data/bot.db"
    demo: bool = False
    managed: bool = True
    journal_url: str = ""
    mode: str = "swing"
    vol_min: float = 0.25
    vol_max: float = 6.0
    pending_bars: int = 6
    deposit: float = 1000.0
    goal_type: str = "month"
    goal_pct: float = 5.0
    daily_loss_limit: float = 2.0
    max_dd: float = 15.0
    max_open_risk: float = 3.0


def load_config(demo=False) -> Config:
    _load_env()
    d = Config()
    return Config(
        telegram_token=_e("TELEGRAM_TOKEN", ""),
        chat_id=_e("TELEGRAM_CHAT_ID", ""),
        balance=_e("ACCOUNT_BALANCE", d.balance),
        risk_pct=_e("RISK_PCT", d.risk_pct),
        max_leverage=_e("MAX_LEVERAGE", d.max_leverage),
        min_rr=_e("MIN_RR", d.min_rr),
        top_n=_e("TOP_N", d.top_n),
        min_quote_volume=_e("MIN_QUOTE_VOLUME", d.min_quote_volume),
        scan_interval=_e("SCAN_INTERVAL", d.scan_interval),
        tf=_e("TIMEFRAME", d.tf),
        htf=_e("HTF", d.htf),
        entry_threshold=_e("ENTRY_THRESHOLD", d.entry_threshold),
        min_confidence=_e("MIN_CONFIDENCE", d.min_confidence),
        max_open=_e("MAX_OPEN", d.max_open),
        cooldown_h=_e("COOLDOWN_H", d.cooldown_h),
        daily_cap=_e("DAILY_CAP", d.daily_cap),
        api_base=_e("API_BASE", d.api_base),
        db_path=_e("DB_PATH", d.db_path),
        demo=demo,
        managed=_e("MANAGED", 1) == 1,
        journal_url=_e("JOURNAL_URL", ""),
        deposit=_e("DEPOSIT", d.deposit),
        goal_type=_e("GOAL_TYPE", d.goal_type),
        goal_pct=_e("GOAL_PCT", d.goal_pct),
        daily_loss_limit=_e("DAILY_LOSS_LIMIT", d.daily_loss_limit),
        max_dd=_e("MAX_DD", d.max_dd),
        max_open_risk=_e("MAX_OPEN_RISK", d.max_open_risk),
    )


def make_profiles(base, modes):
    """swing = обычный режим (1h/4h), scalp = скальпинг (5m/1h, самые ликвидные пары)."""
    out = []
    for m in modes:
        if m == "swing":
            out.append(replace(base, mode="swing"))
        elif m == "scalp":
            out.append(replace(
                base, mode="scalp", tf="5m", htf="1h", top_n=min(base.top_n, 15), scan_interval=60,
                sl_atr=1.2, tp_atr=2.4, max_hold=24, fee=_e("SCALP_FEE", 0.0005), min_rr=1.6,
                cooldown_h=1.0, vol_min=0.10, vol_max=2.5, entry_threshold=0.45, bt_min_trades=25,
                pending_bars=3, min_confidence=70.0, min_rr=1.8, max_per_cycle=2, daily_cap=20,
                min_quote_volume=base.min_quote_volume if base.demo else max(base.min_quote_volume, 100_000_000.0)))
    return out
