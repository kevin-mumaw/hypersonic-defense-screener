# signals.py
# Calculates technical signals for all tickers in the universe
# Signals: MA20, MA50, RSI(14), Volume vs 20-day average
# These form the technical component (40%) of the composite score
# MA200 was removed 2026-11-07: it can never compute on the 6-month
# fetch window (~128 rows < 200), nothing consumed it, and the spec
# listed it as part of the trend signal although the code never
# scored it (see docs/CHANGELOG.md [2.10]).

import pandas as pd
from data import fetch_universe_data


def calculate_rsi(series, period=14):
    """
    Calculate Relative Strength Index (RSI), Wilder's smoothed.

    Wilder's smoothing (alpha = 1/period), seeded with the simple
    average of the first `period` gains/losses — the standard RSI
    shown on TradingView/Yahoo. Switched from the simple-moving-
    average variant 2026-12-11 (Kevin's call): the SMA variant
    read 15.2 where Wilder's read 30.6 on the same closes
    (audit 2026-11-07).

    Edge cases: fewer than period+1 closes returns all NaN (not
    enough data to seed); zero average loss with gains present
    reads 100; zero average gain with losses present reads 0;
    a perfectly flat series (both zero) reads 50, neutral.
    """
    delta = series.diff()
    gain  = delta.where(delta > 0, 0.0)
    loss  = -delta.where(delta < 0, 0.0)

    rsi = pd.Series(float("nan"), index=series.index, dtype=float)
    if len(series) < period + 1:
        return rsi

    gains  = gain.iloc[1:].tolist()    # first delta is NaN
    losses = loss.iloc[1:].tolist()

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    def _rsi(avg_gain, avg_loss):
        if avg_loss == 0:
            return 100.0 if avg_gain > 0 else 50.0
        if avg_gain == 0:
            return 0.0
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    # Seed value sits on the (period+1)-th close (index `period`).
    rsi.iloc[period] = _rsi(avg_gain, avg_loss)
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        rsi.iloc[i + 1] = _rsi(avg_gain, avg_loss)
    return rsi


def calculate_signals(ticker, df):
    """
    Calculate all technical signals for a single ticker.
    """
    # Handle yfinance MultiIndex columns
    if isinstance(df.columns, pd.MultiIndex):
        close  = df[("Close",  ticker)].dropna()
        volume = df[("Volume", ticker)].dropna()
    else:
        close  = df["Close"].squeeze().dropna()
        volume = df["Volume"].squeeze().dropna()

    # Moving averages
    ma20  = close.rolling(window=20).mean()
    ma50  = close.rolling(window=50).mean()

    # RSI
    rsi = calculate_rsi(close)

    # Volume vs 20-day average
    vol_avg20 = volume.rolling(window=20).mean()

    # Latest values
    latest_close   = float(close.iloc[-1])
    latest_ma20    = float(ma20.iloc[-1])
    latest_ma50    = float(ma50.iloc[-1])
    latest_rsi     = float(rsi.iloc[-1])
    latest_vol     = float(volume.iloc[-1])
    latest_vol_avg = float(vol_avg20.iloc[-1])

    # Signal interpretations
    above_ma20   = latest_close > latest_ma20
    above_ma50   = latest_close > latest_ma50
    ma20_vs_ma50 = latest_ma20 > latest_ma50
    vol_confirmed = latest_vol > latest_vol_avg

    # A series too short for MA50 (50 rows) cannot compute the full
    # component set — every input goes NaN and the technical score
    # collapses to 0, which reads as a terrible setup instead of
    # "not enough data". score_universe() excludes these tickers
    # from the ranking and counts them as missing.
    insufficient_data = len(close) < 50

    # Day over day change
    if len(close) >= 2:
        prev_close = float(close.iloc[-2])
        day_change = (latest_close - prev_close) / prev_close * 100
    else:
        day_change = 0.0

    # Gap flag
    if day_change >= 5.0:
        gap_flag = f"GAP UP +{day_change:.1f}% — wait for pullback"
    elif day_change <= -5.0:
        gap_flag = f"GAP DOWN {day_change:.1f}% — monitor support"
    else:
        gap_flag = None

    # RSI interpretation
    if latest_rsi >= 70:
        rsi_signal = "OVERBOUGHT"
    elif latest_rsi <= 30:
        rsi_signal = "OVERSOLD"
    else:
        rsi_signal = "NEUTRAL"

    # Trend interpretation
    if above_ma50 and above_ma20:
        trend = "BULLISH"
    elif not above_ma50 and not above_ma20:
        trend = "BEARISH"
    else:
        trend = "MIXED"

    return {
        "ticker"       : ticker,
        "close"        : round(latest_close, 2),
        "ma20"         : round(latest_ma20, 2),
        "ma50"         : round(latest_ma50, 2),
        "rsi"          : round(latest_rsi, 1),
        "rsi_signal"   : rsi_signal,
        "above_ma20"   : above_ma20,
        "above_ma50"   : above_ma50,
        "ma20_vs_ma50" : ma20_vs_ma50,
        "vol_confirmed": vol_confirmed,
        "trend"        : trend,
        "day_change"   : round(day_change, 1),
        "gap_flag"     : gap_flag,
        "rows"         : len(close),
        "insufficient_data": insufficient_data,
    }


def calculate_universe_signals(period="6mo"):
    """
    Calculate technical signals for all tickers in the universe.
    """
    universe_data = fetch_universe_data(period=period)

    print("\n--- Technical Signals ---\n")
    print(f"{'Ticker':<6} {'Close':>8} {'MA20':>8} "
          f"{'MA50':>8} {'RSI':>6} {'RSI Sig':<12} "
          f"{'Trend':<8} {'Vol OK'}")
    print("-" * 75)

    all_signals = {}

    for ticker, df in universe_data.items():
        signals = calculate_signals(ticker, df)
        all_signals[ticker] = signals

        print(
            f"{signals['ticker']:<6} "
            f"${signals['close']:>7.2f} "
            f"${signals['ma20']:>7.2f} "
            f"${signals['ma50']:>7.2f} "
            f"{signals['rsi']:>6.1f} "
            f"{signals['rsi_signal']:<12} "
            f"{signals['trend']:<8} "
            f"{'YES' if signals['vol_confirmed'] else 'NO'}"
        )

    print("\nNote: RSI is Wilder's smoothed RSI (14-day), the "
          "standard variant shown on TradingView/Yahoo.")

    return all_signals


if __name__ == "__main__":
    signals = calculate_universe_signals(period="6mo")