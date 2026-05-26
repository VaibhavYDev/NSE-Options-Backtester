import pandas as pd
import numpy as np
from core.backtester import Trade, Leg
from core.indicators import get_atm_strike, get_strikes_near_atm


# Multi-Leg Strategies
# ─────────────────────
# Covered: Bull Call Spread, Bear Put Spread, Iron Condor, ATM Straddle
#
# All of these sell premium in some way so the P&L math is a bit different
# from just buying options. The backtester handles it via the Leg action field.
#
# Strike selection: we try to pick OTM by one strike step automatically.
# If the data doesn't have the exact strikes we need, we fall back to ATM.


SPREADS = ["Bull Call Spread", "Bear Put Spread", "Iron Condor", "Straddle"]


def run(day_df, date, config, equity):
    spread_type = config.get("spread_type", "Bull Call Spread")
    lot_size    = config.get("lot_size", 50)
    lots        = config.get("lots", 1)

    spot = day_df["underlying"].dropna()
    if spot.empty:
        return []
    spot_price = float(spot.iloc[0])

    strikes = sorted(day_df["strike"].dropna().unique().tolist())
    if len(strikes) < 2:
        return []

    atm = get_atm_strike(spot_price, strikes)
    nearby = get_strikes_near_atm(spot_price, strikes, n=8)

    if spread_type == "Bull Call Spread":
        return _bull_call(day_df, date, spot_price, atm, nearby, lots, lot_size)
    elif spread_type == "Bear Put Spread":
        return _bear_put(day_df, date, spot_price, atm, nearby, lots, lot_size)
    elif spread_type == "Iron Condor":
        return _iron_condor(day_df, date, spot_price, atm, nearby, lots, lot_size)
    elif spread_type == "Straddle":
        return _straddle(day_df, date, spot_price, atm, lots, lot_size)
    return []


# ── individual spread builders ────────────────────────────────────────────────

def _bull_call(day_df, date, spot, atm, nearby, lots, lot_size):
    # buy ATM CE, sell OTM CE (one strike above)
    strikes_above = [s for s in nearby if s > atm]
    otm_ce = strikes_above[0] if strikes_above else atm

    buy_leg  = _get_leg(day_df, atm,    "CE", "BUY",  lots, lot_size, date)
    sell_leg = _get_leg(day_df, otm_ce, "CE", "SELL", lots, lot_size, date)
    if buy_leg is None or sell_leg is None:
        return []

    t = Trade(strategy="Bull Call Spread", entry_date=date,
              notes=f"Buy {atm}CE / Sell {otm_ce}CE")
    t.legs = [buy_leg, sell_leg]
    return [t]


def _bear_put(day_df, date, spot, atm, nearby, lots, lot_size):
    # buy ATM PE, sell OTM PE (one strike below)
    strikes_below = [s for s in nearby if s < atm]
    otm_pe = strikes_below[-1] if strikes_below else atm

    buy_leg  = _get_leg(day_df, atm,    "PE", "BUY",  lots, lot_size, date)
    sell_leg = _get_leg(day_df, otm_pe, "PE", "SELL", lots, lot_size, date)
    if buy_leg is None or sell_leg is None:
        return []

    t = Trade(strategy="Bear Put Spread", entry_date=date,
              notes=f"Buy {atm}PE / Sell {otm_pe}PE")
    t.legs = [buy_leg, sell_leg]
    return [t]


def _iron_condor(day_df, date, spot, atm, nearby, lots, lot_size):
    # sell OTM CE + sell OTM PE, buy further OTM for protection
    strikes_above = sorted([s for s in nearby if s > atm])
    strikes_below = sorted([s for s in nearby if s < atm], reverse=True)

    if len(strikes_above) < 2 or len(strikes_below) < 2:
        return []

    sell_ce = strikes_above[0]
    buy_ce  = strikes_above[1]
    sell_pe = strikes_below[0]
    buy_pe  = strikes_below[1]

    legs = [
        _get_leg(day_df, sell_ce, "CE", "SELL", lots, lot_size, date),
        _get_leg(day_df, buy_ce,  "CE", "BUY",  lots, lot_size, date),
        _get_leg(day_df, sell_pe, "PE", "SELL", lots, lot_size, date),
        _get_leg(day_df, buy_pe,  "PE", "BUY",  lots, lot_size, date),
    ]
    if any(l is None for l in legs):
        return []

    t = Trade(strategy="Iron Condor", entry_date=date,
              notes=f"Sell {sell_pe}PE/{sell_ce}CE, Buy {buy_pe}PE/{buy_ce}CE")
    t.legs = legs
    return [t]


def _straddle(day_df, date, spot, atm, lots, lot_size):
    # sell ATM CE + ATM PE — classic non-directional premium capture
    ce_leg = _get_leg(day_df, atm, "CE", "SELL", lots, lot_size, date)
    pe_leg = _get_leg(day_df, atm, "PE", "SELL", lots, lot_size, date)
    if ce_leg is None or pe_leg is None:
        return []

    t = Trade(strategy="Straddle", entry_date=date, notes=f"Sell {atm}CE + {atm}PE")
    t.legs = [ce_leg, pe_leg]
    return [t]


def _get_leg(day_df, strike, otype, action, lots, lot_size, date):
    row = day_df[(day_df["strike"] == strike) & (day_df["option_type"] == otype)]
    if row.empty:
        return None
    px  = float(row["close"].iloc[0])
    sym = str(row["symbol"].iloc[0])
    return Leg(sym, strike, otype, action, lots, lot_size, px, date)


DEFAULT_CONFIG = {
    "spread_type": "Bull Call Spread",
    "lot_size":    50,
    "lots":        1,
    "sl_pct":      40.0,
    "tp_pct":      60.0,
    "brokerage":   20,
    "capital":     500_000,
}

DESCRIPTION = """
**Multi-Leg Strategies**

Four spread/combination strategies:

| Strategy | Structure |
|---|---|
| Bull Call Spread | Buy ATM CE + Sell OTM CE |
| Bear Put Spread | Buy ATM PE + Sell OTM PE |
| Iron Condor | Sell OTM CE + OTM PE, buy further OTM wings |
| Straddle | Sell ATM CE + ATM PE |

Iron Condor and Straddle are premium-selling strategies — they profit from low volatility and time decay.
"""
