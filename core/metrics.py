import pandas as pd
import numpy as np


def sharpe(equity_curve, rfr=0.065):
    if len(equity_curve) < 2:
        return 0.0
    returns = equity_curve.pct_change().dropna()
    if returns.std() == 0:
        return 0.0
    daily_rfr = rfr / 252
    excess = returns - daily_rfr
    return round(float(excess.mean() / excess.std() * np.sqrt(252)), 3)


def max_drawdown(equity_curve):
    if equity_curve.empty:
        return 0.0
    roll_max = equity_curve.cummax()
    dd = (equity_curve - roll_max) / roll_max
    return round(float(dd.min()) * 100, 2)  # returns as %


def cagr(equity_curve):
    if len(equity_curve) < 2:
        return 0.0
    start = equity_curve.iloc[0]
    end = equity_curve.iloc[-1]
    n_years = (equity_curve.index[-1] - equity_curve.index[0]).days / 365.25
    if n_years <= 0 or start <= 0:
        return 0.0
    return round(float((end / start) ** (1 / n_years) - 1) * 100, 2)


def win_rate(trades_df):
    if trades_df.empty or "win" not in trades_df.columns:
        return 0.0
    return round(float(trades_df["win"].mean()) * 100, 2)


def profit_factor(trades_df):
    if trades_df.empty:
        return 0.0
    wins = trades_df[trades_df["pnl"] > 0]["pnl"].sum()
    losses = trades_df[trades_df["pnl"] < 0]["pnl"].abs().sum()
    if losses == 0:
        return float("inf")
    return round(float(wins / losses), 3)


def calmar(equity_curve):
    c = cagr(equity_curve)
    dd = abs(max_drawdown(equity_curve))
    if dd == 0:
        return 0.0
    return round(c / dd, 3)


def avg_trade(trades_df):
    if trades_df.empty:
        return 0.0
    return round(float(trades_df["pnl"].mean()), 2)


def summary(equity_curve, trades_df, initial_capital):
    total_pnl = 0.0
    if not trades_df.empty and "pnl" in trades_df.columns:
        total_pnl = float(trades_df["pnl"].sum())

    return {
        "Total Trades":     len(trades_df),
        "Win Rate":         f"{win_rate(trades_df):.1f}%",
        "Total P&L":        f"₹{total_pnl:,.0f}",
        "CAGR":             f"{cagr(equity_curve):.2f}%",
        "Sharpe Ratio":     sharpe(equity_curve),
        "Max Drawdown":     f"{max_drawdown(equity_curve):.2f}%",
        "Calmar Ratio":     calmar(equity_curve),
        "Profit Factor":    profit_factor(trades_df),
        "Avg Trade P&L":    f"₹{avg_trade(trades_df):,.0f}",
        "Final Capital":    f"₹{equity_curve.iloc[-1]:,.0f}" if not equity_curve.empty else "—",
    }
