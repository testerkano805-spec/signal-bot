"""Opt-in live integration check. Run with LIVE_MARKET_CHECK=1."""
import os
import sys
from trade_intelligence.providers.source_profiles import fetch_btc_usd_consensus

def main():
    if os.getenv("LIVE_MARKET_CHECK") != "1":
        print("SKIP: set LIVE_MARKET_CHECK=1 to enable external API calls")
        return 0
    result = fetch_btc_usd_consensus(timeframe="1h", limit=80, tolerance_pct=0.15,
                                     timeout_seconds=35)
    report = result.report
    print(f"status={report.status}")
    print(f"symbol={report.symbol} timeframe={report.timeframe}")
    print(f"aligned_timestamp={report.aligned_timestamp}")
    print(f"reference_price={report.reference_price}")
    print(f"max_deviation_pct={report.max_deviation_pct}")
    for check in report.checks:
        print(f"provider={check.provider} valid={check.valid} reason={check.reason}")
    for failure in result.failures:
        print(f"provider_failure={failure.provider}: {failure.error}")
    if report.status != "CONFIRMED" or len([c for c in report.checks if c.valid]) < 3:
        print("FAIL: three-source live consensus was not confirmed")
        return 1
    print("PASS: three independent live providers returned aligned, quality-checked candles")
    return 0

if __name__ == "__main__":
    sys.exit(main())
