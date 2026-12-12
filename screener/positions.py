# positions.py
# Manual positions file for Agentic account (••••5038)
# Updated after each trade execution via Claude + Robinhood MCP

from datetime import date

POSITIONS = {
    "HWM" : {"shares": 1.184490, "avg_cost": 244.88},
    "HEI" : {"shares": 0.259609, "avg_cost": 300.53},
    "LOAR": {"shares": 1.304726, "avg_cost": 68.98},
    "AXON": {"shares": 0.300347, "avg_cost": 466.13},
    "CW"  : {"shares": 0.151498, "avg_cost": 619.48},
    "ATI" : {"shares": 0.446567, "avg_cost": 208.57},
    "KRMN": {"shares": 0.920979, "avg_cost": 54.29},
    "KTOS": {"shares": 2.631636, "avg_cost": 45.35},
    "PLTR": {"shares": 1.732506, "avg_cost": 178.87},
}

CASH = 126.04
LAST_UPDATED = "2026-12-11"

# Manual overrides — bypass shock triggers for deliberate positions
# Format: ticker: (reason, expiry_date)
# Expiry date: when to reassess — engine flags again after this date
OVERRIDES = {
       "PLTR": (
       "DELIBERATE_ADD — bought $100 at $167.85 after market drop and earnings, Nov 3. "
       "Review if guidance cut or close below $150.",
       "2026-12-31"),
       
       "HWM": (
       "DELIBERATE_OVERWEIGHT — contrarian thesis buy at discount "
        "after SpaceX/turbine blade noise. Analyst targets $316-350. "
        "Renewed Nov 1. Trim sooner if thesis breaks: guidance cut or "
        "close below $180.",
        "2026-12-31"  # Reassess December 31
    ),
}

# Open WATCH flags — the rebalance engine will not BUY these tickers
# (sells are unaffected). Remove a ticker once the concern is resolved.
WATCH = {
    "KRMN": "Governance watch — CFO departure Aug 2026, J Capital short report",
}
MIN_BUY_SCORE = 55   # shock/drift buys need a composite score at or above this (and RSI < 70)


def expired_overrides(today=None):
    """Return [(ticker, expiry)] for overrides past their expiry date.

    An expired override no longer blocks trades, but it stays in
    OVERRIDES until Kevin renews or drops it — reports warn about
    each one so the reassessment date cannot pass silently.
    """
    today = today or date.today()
    return [(ticker, expiry)
            for ticker, (_reason, expiry) in OVERRIDES.items()
            if date.fromisoformat(expiry) < today]


if __name__ == "__main__":
    print(f"Positions as of {LAST_UPDATED}")
    print(f"Cash: ${CASH:.2f}\n")
    for ticker, pos in POSITIONS.items():
        print(f"  {ticker:<6} — {pos['shares']:.4f} shares @ ${pos['avg_cost']:.2f}")
