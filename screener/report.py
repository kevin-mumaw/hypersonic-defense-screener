# report.py
# Generates human-readable narrative summary of screener output
# Output: markdown format, saved to logs/briefing_YYYY-MM-DD.md
# Also prints to terminal for quick reference
# Designed to read like a morning briefing, not a data table

from datetime import date
from score import score_universe
from earnings import run_earnings_check, generate_earnings_report
from positions import expired_overrides
import os


def get_universe_posture(scores):
    """
    Determine overall universe posture based on
    distribution of composite scores.

    Returns (posture, counts) where counts separates WEAK and
    CRITICAL — the old code lumped them (both counted as "weak"),
    so a universe sliding into CRITICAL read the same as one sliding
    into WEAK. The bearish thresholds still count WEAK + CRITICAL
    together (a CRITICAL ticker is weak-or-worse); the split is
    visible in the counts.
    """
    strong   = sum(1 for s in scores if s["composite"] >= 75)
    neutral  = sum(1 for s in scores if 50 <= s["composite"] < 75)
    weak     = sum(1 for s in scores if 25 <= s["composite"] < 50)
    critical = sum(1 for s in scores if s["composite"] < 25)
    weak_or_worse = weak + critical
    total    = len(scores)

    if strong >= total * 0.5:
        posture = "BULLISH"
    elif weak_or_worse >= total * 0.5:
        posture = "BEARISH"
    elif strong >= total * 0.3:
        posture = "CAUTIOUSLY BULLISH"
    elif weak_or_worse >= total * 0.3:
        posture = "CAUTIOUSLY BEARISH"
    else:
        posture = "MIXED"

    counts = {"strong": strong, "neutral": neutral, "weak": weak,
              "critical": critical, "total": total}
    return posture, counts


def generate_signal_groups(signals):
    """
    Group tickers by signal pattern for narrative generation.
    """
    groups = {
        "overbought"         : [],
        "bullish_volume"     : [],
        "bullish_neutral"    : [],
        "mixed"              : [],
        "bearish"            : [],
        "oversold"           : [],
    }

    for ticker, s in signals.items():
        trend = s["trend"]
        rsi   = s["rsi"]
        vol   = s["vol_confirmed"]

        # Overbought first, whatever the trend: the old code only
        # grouped BULLISH overbought names, so MIXED-trend KTOS
        # (RSI 72.8) and PLTR (RSI 74.7) were omitted from the
        # overbought group and listed as "mixed, no action bias"
        # while the table flagged them OVERBOUGHT (2026-12-11).
        if rsi >= 70:
            groups["overbought"].append(ticker)
        elif trend == "BULLISH" and vol:
            groups["bullish_volume"].append(ticker)
        elif trend == "BULLISH":
            groups["bullish_neutral"].append(ticker)
        elif trend == "BEARISH":
            groups["bearish"].append(ticker)
        elif rsi <= 30:
            groups["oversold"].append(ticker)
        else:
            groups["mixed"].append(ticker)

    return groups


def generate_markdown(scores, signals, missing=None, today=None):
    """
    Generate markdown formatted narrative report.

    Args:
        scores: ranked list of score dicts from score_universe()
        signals: technical signals dict from score_universe()
        missing: [{ticker, reason}] tickers excluded from the ranking
            (fetch failed / insufficient data) — printed as a warning
            instead of presenting a partial ranking as complete
    """
    posture, counts = get_universe_posture(scores)
    groups  = generate_signal_groups(signals)
    today_date = today or date.today()
    today   = today_date.strftime("%B %d, %Y")

    lines = []

    # Header
    lines.append("# Hypersonic Defense Screener")
    lines.append(f"## Daily Briefing — {today}")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Universe posture
    lines.append(f"## Universe Posture: {posture}")
    lines.append(f"Strong {counts['strong']} · Neutral {counts['neutral']} · "
                 f"Weak {counts['weak']} · Critical {counts['critical']} "
                 f"(of {counts['total']} scored)")
    lines.append("")

    # Expired manual overrides: no longer blocking trades, but the
    # reassessment date must not pass silently.
    expired = expired_overrides(today_date)
    for ticker, expiry in expired:
        lines.append(
            f"> ⚠️ **Override expired:** {ticker} override expired "
            f"{expiry} — renew or drop it in positions.py."
        )
    if expired:
        lines.append("")

    # Narrative
    lines.append("## Immediate Observations")
    lines.append("")

    if groups["overbought"]:
        tickers = ", ".join(groups["overbought"])
        lines.append(
            f"- **{tickers}** — Overbought (RSI 70+). "
            f"Strong momentum but extended — not ideal entry points right now."
        )

    if groups["bullish_volume"]:
        tickers = ", ".join(groups["bullish_volume"])
        lines.append(
            f"- **{tickers}** — Bullish trend with volume confirmation. "
            f"Strongest technical setup in the universe today."
        )

    if groups["bullish_neutral"]:
        tickers = ", ".join(groups["bullish_neutral"])
        lines.append(
            f"- **{tickers}** — Bullish trend, neutral RSI. "
            f"Cleaner setups — momentum building without being extended."
        )

    if groups["mixed"]:
        tickers = ", ".join(groups["mixed"])
        lines.append(
            f"- **{tickers}** — Mixed signals, neither clearly "
            f"bullish nor bearish. No action bias."
        )

    if groups["bearish"]:
        tickers = ", ".join(groups["bearish"])
        lines.append(
            f"- **{tickers}** — Bearish trend, trading below key "
            f"moving averages. Warrants caution — review thesis fit."
        )

    if groups["oversold"]:
        tickers = ", ".join(groups["oversold"])
        lines.append(
            f"- **{tickers}** — Oversold (RSI 30 or below). "
            f"Potential reversal candidate — monitor closely."
        )

    lines.append("")
    lines.append("---")
    lines.append("")

    # Signals table
    lines.append("## Technical Signals")
    lines.append("")
    lines.append("| Ticker | Close | MA20 | MA50 | RSI | RSI Signal | Trend | Vol Confirmed |")
    lines.append("|--------|------:|-----:|-----:|----:|------------|-------|---------------|")

    for ticker, s in signals.items():
        lines.append(
            f"| {ticker} "
            f"| ${s['close']:,.2f} "
            f"| ${s['ma20']:,.2f} "
            f"| ${s['ma50']:,.2f} "
            f"| {s['rsi']:.1f} "
            f"| {s['rsi_signal']} "
            f"| {s['trend']} "
            f"| {'YES' if s['vol_confirmed'] else 'NO'} |"
        )

    lines.append("")
    lines.append("> RSI is the simple-moving-average variant (14-day rolling "
                 "mean), not Wilder's smoothed RSI — it may differ from the "
                 "RSI shown on TradingView/Yahoo, especially after sharp moves.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Scores table
    lines.append("## Composite Scores")
    lines.append("")
    if missing:
        names = ", ".join(f"{m['ticker']} ({m['reason']})" for m in missing)
        lines.append(f"> ⚠️ **Partial ranking:** {len(missing)} ticker(s) "
                     f"missing — {names}. The table below is incomplete.")
        lines.append("")
    lines.append("| Rank | Ticker | Technical | Fundamental | Thesis | Score | Signal | Gate | Action |")
    lines.append("|------|--------|----------:|------------:|-------:|------:|--------|------|--------|")

    for i, s in enumerate(scores, 1):
        fund = (f"{s['fundamental']:.1f}"
                if s.get("fundamental_available", True) else "N/A")
        lines.append(
            f"| {i} "
            f"| {s['ticker']} "
            f"| {s['technical']:.1f} "
            f"| {fund} "
            f"| {s['thesis']:.1f} "
            f"| {s['composite']:.1f} "
            f"| {s['signal']} "
            f"| {s.get('buy_gate', '—')} "
            f"| {s['action']} |"
        )

    lines.append("")
    lines.append("---")
    lines.append("")
    # Gap flags
    gap_flags = [
        (s["ticker"], signals[s["ticker"]].get("gap_flag"))
        for s in scores
        if signals.get(s["ticker"], {}).get("gap_flag")
    ]

    if gap_flags:
        lines.append("## ⚠️ Gap Alerts")
        lines.append("")
        for ticker, flag in gap_flags:
            lines.append(f"- **{ticker}** — {flag}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # --- Earnings Calendar ---
    try:
        gap_flags = {ticker: signals[ticker].get("gap_flag") 
                    for ticker in signals}
        earnings_dates, alerts, failures = run_earnings_check(
            gap_flags=gap_flags)
        earnings_section = generate_earnings_report(
            earnings_dates, alerts, failures)
        lines.append(earnings_section)
        lines.append("")
        lines.append("---")
        lines.append("")
    except Exception as e:
        # Never silently drop the earnings section: a failed check is
        # not the same as no upcoming earnings.
        lines.append("## 📅 Earnings Calendar")
        lines.append("")
        lines.append(
            f"> ⚠️ Earnings data unavailable "
            f"({type(e).__name__}: {e}). The earnings check failed — "
            f"this is not the same as no upcoming earnings."
        )
        lines.append("")
        lines.append("---")
        lines.append("")
# Notes
    lines.append("## Notes")
    lines.append("")
    lines.append(
        "> Scores reflect real fundamental data (revenue growth, margins, "
        "debt/equity, earnings growth) and manually set thesis alignment scores."
    )
    lines.append(
        "> This report is for personal research purposes only. "
        "Nothing here constitutes financial advice."
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(
        f"*Generated by Hypersonic Defense Screener — {today}*"
    )

    return "\n".join(lines)


def save_report(markdown):
    """
    Save markdown report to logs folder with dated filename.
    """
    today    = date.today().strftime("%Y-%m-%d")
    filename = f"briefing_{today}.md"

    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root  = os.path.dirname(script_dir)
    logs_dir   = os.path.join(repo_root, "logs")
    filepath   = os.path.join(logs_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(markdown)

    print(f"Report saved: logs/{filename}")
    return filepath


def run_report():
    """
    Run full screener and generate markdown report.
    """
    # score_universe() already fetches the signals — reuse them
    # instead of fetching the universe a second time (the old code
    # called calculate_universe_signals() again here, doubling the
    # yfinance load and the flakiness surface for no reason).
    scores, missing, signals = score_universe()
    markdown = generate_markdown(scores, signals, missing=missing)

    save_report(markdown)

    print("\n\n")
    print(markdown)

    return markdown


if __name__ == "__main__":
    run_report()