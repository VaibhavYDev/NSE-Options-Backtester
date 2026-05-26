import pandas as pd
import numpy as np
from core.backtester import Trade, Leg
from core.indicators import get_atm_strike, add_pcr


# PCR Reversal Strategy
# ─────────────────────
# Basic idea: when PCR gets really high (> threshold), markets are oversold on
# puts, so we expect a bounce — buy CE. When PCR is really low (< threshold),
# puts are being ignored and calls are crowded — buy PE as a reversal play.
#
# Works best on weekly expiry options around 0.8/1.3 thresholds.
# The signal is pretty laggy on daily data, so don't expect miracles.


def run(day_df, date, config, equity):
    lot_size   = config.get("lot_size", 50)
    lots       = config.get("lots", 1)
    upper_pcr  = config.get("pcr_upper", 1.3)
    lower_pcr  = config.get("pcr_lower", 0.8)

    trades = []

    if "pcr" not in day_df.columns:
        return trades

    pcr_val = day_df["pcr"].dropna()
    if pcr_val.empty:
        return trades
    pcr = float(pcr_val.iloc[0])

    spot = day_df["underlying"].dropna()
    if spot.empty:
        return trades
    spot_price = float(spot.iloc[0])

    strikes = day_df["strike"].dropna().unique().tolist()
    if not strikes:
        return trades
    atm = get_atm_strike(spot_price, strikes)

    if pcr >= upper_pcr:
        # oversold — buy CE
        leg_df = day_df[(day_df["strike"] == atm) & (day_df["option_type"] == "CE")]
        if leg_df.empty:
            return trades
        entry_px = float(leg_df["close"].iloc[0])
        sym = str(leg_df["symbol"].iloc[0])

        t = Trade(strategy="PCR Reversal", entry_date=date, notes=f"PCR={pcr:.2f} > {upper_pcr}")
        t.legs.append(Leg(sym, atm, "CE", "BUY", lots, lot_size, entry_px, date))
        trades.append(t)

    elif pcr <= lower_pcr:
        # overbought — buy PE
        leg_df = day_df[(day_df["strike"] == atm) & (day_df["option_type"] == "PE")]
        if leg_df.empty:
            return trades
        entry_px = float(leg_df["close"].iloc[0])
        sym = str(leg_df["symbol"].iloc[0])

        t = Trade(strategy="PCR Reversal", entry_date=date, notes=f"PCR={pcr:.2f} < {lower_pcr}")
        t.legs.append(Leg(sym, atm, "PE", "BUY", lots, lot_size, entry_px, date))
        trades.append(t)

    return trades


DEFAULT_CONFIG = {
    "pcr_upper": 1.3,
    "pcr_lower": 0.8,
    "lot_size":  50,
    "lots":      1,
    "sl_pct":    30.0,
    "tp_pct":    60.0,
    "brokerage": 20,
    "capital":   500_000,
}

DESCRIPTION = """
**PCR Reversal**

Trades mean-reversion based on extreme Put-Call Ratio readings.

- PCR > upper threshold → markets are too bearish → buy ATM CE
- PCR < lower threshold → markets are too bullish → buy ATM PE

Works best on NIFTY/BANKNIFTY weekly options. Needs daily or intraday data with OI.
"""
