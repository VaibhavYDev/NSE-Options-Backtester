import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Leg:
    # one leg of a trade (buy or sell, CE or PE, at a specific strike)
    symbol: str
    strike: float
    option_type: str   # CE or PE
    action: str        # BUY or SELL
    qty: int           # number of lots
    lot_size: int
    entry_price: float
    entry_date: pd.Timestamp
    exit_price: float = 0.0
    exit_date: Optional[pd.Timestamp] = None

    def pnl(self):
        mult = 1 if self.action == "BUY" else -1
        return mult * (self.exit_price - self.entry_price) * self.qty * self.lot_size


@dataclass
class Trade:
    legs: List[Leg] = field(default_factory=list)
    entry_date: Optional[pd.Timestamp] = None
    exit_date: Optional[pd.Timestamp] = None
    strategy: str = ""
    notes: str = ""

    def total_pnl(self):
        return sum(l.pnl() for l in self.legs)

    def is_open(self):
        return self.exit_date is None

    def duration_days(self):
        if self.exit_date and self.entry_date:
            return (self.exit_date - self.entry_date).days
        return None


def run_backtest(df, strategy_fn, config):
    """
    Main simulation loop.

    df         — enriched options dataframe
    strategy_fn — function(df, date, config) -> list of Trade openings
    config     — dict with lot_size, capital, sl_pct, tp_pct, brokerage, etc.

    Returns:
        trades     — list of closed Trade objects
        equity_curve — pd.Series indexed by date
    """
    lot_size  = config.get("lot_size", 50)
    capital   = config.get("capital", 500_000)
    sl_pct    = config.get("sl_pct", 20.0)   # stop loss as % of premium paid
    tp_pct    = config.get("tp_pct", 50.0)   # take profit as % of premium paid
    brokerage = config.get("brokerage", 20)  # flat per order (Zerodha style)

    dates = sorted(df["date"].unique())
    equity = capital
    equity_curve = []
    open_trades: List[Trade] = []
    closed_trades: List[Trade] = []

    for date in dates:
        day_df = df[df["date"] == date].copy()

        # check SL/TP on open trades
        still_open = []
        for trade in open_trades:
            closed = _check_exit(trade, day_df, sl_pct, tp_pct, date)
            if closed:
                pnl = trade.total_pnl() - brokerage * len(trade.legs) * 2
                equity += pnl
                closed_trades.append(trade)
            else:
                still_open.append(trade)
        open_trades = still_open

        # let strategy open new trades
        new_trades = strategy_fn(day_df, date, config, equity)
        for t in new_trades:
            cost = sum(
                l.entry_price * l.qty * l.lot_size * (1 if l.action == "BUY" else 0)
                for l in t.legs
            )
            if cost <= equity * 0.3:  # don't blow more than 30% of capital on one trade
                open_trades.append(t)
                equity -= brokerage * len(t.legs)

        equity_curve.append({"date": date, "equity": equity})

    # force-close anything still open at end of data
    last_date = dates[-1] if dates else None
    last_df = df[df["date"] == last_date] if last_date is not None else pd.DataFrame()
    for trade in open_trades:
        _force_close(trade, last_df, last_date)
        pnl = trade.total_pnl() - brokerage * len(trade.legs)
        equity += pnl
        closed_trades.append(trade)

    eq_series = pd.DataFrame(equity_curve).set_index("date")["equity"] if equity_curve else pd.Series(dtype=float)
    return closed_trades, eq_series


def _check_exit(trade, day_df, sl_pct, tp_pct, date):
    # look up current prices for each leg and check if SL/TP is hit
    all_closed = True
    for leg in trade.legs:
        row = day_df[(day_df["symbol"] == leg.symbol) & (day_df["option_type"] == leg.option_type)]
        if row.empty:
            all_closed = False
            continue
        curr_price = float(row["close"].iloc[0])
        cost_basis = leg.entry_price
        if cost_basis <= 0:
            continue
        chg_pct = (curr_price - cost_basis) / cost_basis * 100
        if leg.action == "BUY":
            if chg_pct <= -sl_pct or chg_pct >= tp_pct:
                leg.exit_price = curr_price
                leg.exit_date = date
        else:  # SELL — profit when price falls
            if chg_pct >= sl_pct or chg_pct <= -tp_pct:
                leg.exit_price = curr_price
                leg.exit_date = date

    done = all(l.exit_date is not None for l in trade.legs)
    if done:
        trade.exit_date = date
    return done


def _force_close(trade, day_df, date):
    for leg in trade.legs:
        if leg.exit_date is not None:
            continue
        row = day_df[(day_df["symbol"] == leg.symbol) & (day_df["option_type"] == leg.option_type)]
        leg.exit_price = float(row["close"].iloc[0]) if not row.empty else leg.entry_price
        leg.exit_date = date
    trade.exit_date = date


def trades_to_df(trades: List[Trade]) -> pd.DataFrame:
    rows = []
    for t in trades:
        pnl = t.total_pnl()
        rows.append({
            "strategy":    t.strategy,
            "entry_date":  t.entry_date,
            "exit_date":   t.exit_date,
            "duration":    t.duration_days(),
            "legs":        len(t.legs),
            "pnl":         round(pnl, 2),
            "win":         pnl > 0,
            "notes":       t.notes,
        })
    return pd.DataFrame(rows)
