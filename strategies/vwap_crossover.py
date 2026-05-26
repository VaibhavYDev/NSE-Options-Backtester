import pandas as pd
import numpy as np
from core.backtester import Trade, Leg
from core.indicators import get_atm_strike


# VWAP Crossover Strategy
# ────────────────────────
# ⚠️  THIS NEEDS INTRADAY DATA (5-min or 15-min bars).
#     On daily data the VWAP = typical price for the day which is meaningless
#     for crossover signals. The app will show a warning if you try to run
#     this on daily data — but we still allow it so you can see the trade log.
#
# When underlying crosses above VWAP → bullish → buy ATM CE
# When underlying crosses below VWAP → bearish → buy ATM PE
#
# Exit at EOD or when SL/TP is hit.


def run(day_df, date, config, equity):
    lot_size  = config.get("lot_size", 50)
    lots      = config.get("lots", 1)

    trades = []

    if "underlying_vwap" not in day_df.columns:
        return trades

    day_df = day_df.sort_values("date").copy()
    underlying = day_df["underlying"].values
    vwap       = day_df["underlying_vwap"].values

    if len(underlying) < 2:
        return trades

    spot = day_df["underlying"].dropna()
    if spot.empty:
        return trades
    spot_price = float(spot.iloc[-1])

    strikes = day_df["strike"].dropna().unique().tolist()
    if not strikes:
        return trades
    atm = get_atm_strike(spot_price, strikes)

    # detect crossover in this session's bars
    cross_up   = False
    cross_down = False
    for i in range(1, len(underlying)):
        prev_above = underlying[i - 1] > vwap[i - 1]
        curr_above = underlying[i] > vwap[i]
        if not prev_above and curr_above:
            cross_up = True
        elif prev_above and not curr_above:
            cross_down = True

    direction = None
    if cross_up and not cross_down:
        direction = "CE"
    elif cross_down and not cross_up:
        direction = "PE"

    if direction is None:
        return trades

    leg_df = day_df[(day_df["strike"] == atm) & (day_df["option_type"] == direction)]
    if leg_df.empty:
        return trades

    row = leg_df.iloc[0]
    entry_px = float(row["close"])
    sym = str(row["symbol"])

    t = Trade(
        strategy="VWAP Crossover",
        entry_date=date,
        notes=f"{'Cross UP' if direction == 'CE' else 'Cross DOWN'} VWAP at {atm}"
    )
    t.legs.append(Leg(sym, atm, direction, "BUY", lots, lot_size, entry_px, date))
    trades.append(t)

    return trades


DEFAULT_CONFIG = {
    "lot_size":  50,
    "lots":      1,
    "sl_pct":    20.0,
    "tp_pct":    40.0,
    "brokerage": 20,
    "capital":   500_000,
}

DESCRIPTION = """
**VWAP Crossover**

> ⚠️ **Requires intraday data (5-min or 15-min bars).** On daily data the VWAP will  
> equal the session's typical price, so crossover signals won't be meaningful.

Buys ATM options when the underlying spot price crosses the intraday VWAP:

- Cross above VWAP → buy ATM CE
- Cross below VWAP → buy ATM PE

Exits on SL/TP or end of session.
"""
