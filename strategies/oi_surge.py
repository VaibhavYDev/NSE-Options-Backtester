import pandas as pd
import numpy as np
from core.backtester import Trade, Leg
from core.indicators import get_atm_strike


# OI Surge Strategy
# ─────────────────
# When OI jumps sharply on a strike, it usually means fresh positions are being
# built — either a strong directional bet or a big hedge going on.
# We trade in the direction of the underlying move when OI surges.
#
# Ideally you want intraday data for this. On daily data it's a bit slow
# since you only see the EOD OI snapshot.


def run(day_df, date, config, equity):
    lot_size      = config.get("lot_size", 50)
    lots          = config.get("lots", 1)
    surge_thresh  = config.get("oi_surge_pct", 20.0)  # % OI increase to trigger

    trades = []

    if "oi_change_pct" not in day_df.columns:
        return trades

    spot = day_df["underlying"].dropna()
    if spot.empty:
        return trades
    spot_price = float(spot.iloc[0])

    # find strikes with a big OI jump
    surging = day_df[day_df["oi_change_pct"].abs() >= surge_thresh].copy()
    if surging.empty:
        return trades

    strikes = day_df["strike"].dropna().unique().tolist()
    atm = get_atm_strike(spot_price, strikes)

    # use price direction to decide CE or PE
    # compare underlying to its previous close if available
    underlying_vals = day_df["underlying"].dropna()
    prev_underlying = day_df["underlying"].shift(1).dropna()

    # if underlying moved up, bias to CE, else PE
    direction = "CE"
    if len(underlying_vals) > 1:
        if float(underlying_vals.iloc[-1]) < float(underlying_vals.iloc[0]):
            direction = "PE"

    leg_df = surging[(surging["strike"] == atm) & (surging["option_type"] == direction)]
    if leg_df.empty:
        # fallback to any surging ATM contract regardless of direction
        leg_df = surging[surging["strike"] == atm]

    if leg_df.empty:
        return trades

    row = leg_df.iloc[0]
    entry_px = float(row["close"])
    oi_chg = float(row["oi_change_pct"])
    sym = str(row["symbol"])

    t = Trade(
        strategy="OI Surge",
        entry_date=date,
        notes=f"OI jumped {oi_chg:.1f}% on {atm} {direction}"
    )
    t.legs.append(Leg(sym, atm, direction, "BUY", lots, lot_size, entry_px, date))
    trades.append(t)

    return trades


DEFAULT_CONFIG = {
    "oi_surge_pct": 20.0,
    "lot_size":     50,
    "lots":         1,
    "sl_pct":       25.0,
    "tp_pct":       50.0,
    "brokerage":    20,
    "capital":      500_000,
}

DESCRIPTION = """
**OI Surge**

Enters a trade when Open Interest on a strike increases sharply in a single session.

- OI surge > threshold → fresh positions being built → follow the momentum
- Uses underlying price direction to decide CE or PE

Works best on intraday data. On daily data you only see EOD OI, so signals are slower.
"""
