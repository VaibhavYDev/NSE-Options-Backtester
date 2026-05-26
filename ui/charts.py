import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.ticker as mticker
import seaborn as sns
import streamlit as st

# shared style — dark theme to match the app
DARK_BG    = "#0f1117"
CARD_BG    = "#1a1d27"
ACCENT     = "#7c6af7"
GREEN      = "#22c55e"
RED        = "#ef4444"
MUTED      = "#6b7280"
TEXT       = "#e2e8f0"

plt.rcParams.update({
    "figure.facecolor":  DARK_BG,
    "axes.facecolor":    CARD_BG,
    "axes.edgecolor":    "#2d3148",
    "axes.labelcolor":   TEXT,
    "xtick.color":       MUTED,
    "ytick.color":       MUTED,
    "text.color":        TEXT,
    "grid.color":        "#2d3148",
    "grid.linestyle":    "--",
    "grid.alpha":        0.5,
    "font.family":       "sans-serif",
})


def equity_curve(equity: pd.Series, initial_capital: float):
    if equity.empty:
        st.info("No equity data to plot.")
        return

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7), gridspec_kw={"height_ratios": [3, 1]}, sharex=True)
    fig.subplots_adjust(hspace=0.05)

    # top panel — equity curve
    ax1.plot(equity.index, equity.values, color=ACCENT, linewidth=1.8, zorder=3)
    ax1.fill_between(equity.index, initial_capital, equity.values,
                     where=equity.values >= initial_capital, alpha=0.15, color=GREEN, zorder=2)
    ax1.fill_between(equity.index, initial_capital, equity.values,
                     where=equity.values < initial_capital, alpha=0.15, color=RED, zorder=2)
    ax1.axhline(initial_capital, color=MUTED, linewidth=0.8, linestyle="--", alpha=0.6)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"₹{x/1e5:.1f}L"))
    ax1.set_ylabel("Portfolio Value")
    ax1.grid(True, alpha=0.3)
    ax1.set_title("Equity Curve", color=TEXT, fontsize=13, pad=10)

    # bottom panel — drawdown
    roll_max = equity.cummax()
    dd = (equity - roll_max) / roll_max * 100
    ax2.fill_between(equity.index, 0, dd.values, color=RED, alpha=0.5)
    ax2.plot(equity.index, dd.values, color=RED, linewidth=0.8)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.1f}%"))
    ax2.set_ylabel("Drawdown")
    ax2.grid(True, alpha=0.3)

    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    fig.autofmt_xdate(rotation=30)

    st.pyplot(fig)
    plt.close(fig)


def monthly_heatmap(equity: pd.Series):
    if equity.empty or len(equity) < 10:
        return

    monthly = equity.resample("ME").last().pct_change().dropna() * 100
    if monthly.empty:
        return

    monthly_df = monthly.reset_index()
    monthly_df.columns = ["date", "return"]
    monthly_df["year"]  = monthly_df["date"].dt.year
    monthly_df["month"] = monthly_df["date"].dt.strftime("%b")

    pivot = monthly_df.pivot(index="year", columns="month", values="return")
    month_order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    pivot = pivot.reindex(columns=[m for m in month_order if m in pivot.columns])

    fig, ax = plt.subplots(figsize=(12, max(3, len(pivot) * 0.8)))
    sns.heatmap(
        pivot, ax=ax, annot=True, fmt=".1f", cmap="RdYlGn", center=0,
        linewidths=0.5, linecolor="#0f1117",
        annot_kws={"size": 9},
        cbar_kws={"label": "Monthly Return (%)"},
    )
    ax.set_title("Monthly Returns (%)", color=TEXT, fontsize=12, pad=10)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(colors=TEXT)

    st.pyplot(fig)
    plt.close(fig)


def trade_distribution(trades_df: pd.DataFrame):
    if trades_df.empty or "pnl" not in trades_df.columns:
        return

    pnl = trades_df["pnl"].dropna()
    if pnl.empty:
        return

    fig, ax = plt.subplots(figsize=(10, 4))
    colors = [GREEN if v >= 0 else RED for v in pnl]
    ax.bar(range(len(pnl)), pnl.values, color=colors, alpha=0.8, width=0.7)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.axhline(pnl.mean(), color=ACCENT, linewidth=1.2, linestyle="--", label=f"Avg ₹{pnl.mean():,.0f}")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"₹{x:,.0f}"))
    ax.set_xlabel("Trade #")
    ax.set_ylabel("P&L")
    ax.set_title("P&L per Trade", color=TEXT, fontsize=12)
    ax.legend(fontsize=9)
    ax.grid(True, axis="y", alpha=0.3)

    st.pyplot(fig)
    plt.close(fig)


def pnl_histogram(trades_df: pd.DataFrame):
    if trades_df.empty or "pnl" not in trades_df.columns:
        return

    pnl = trades_df["pnl"].dropna()
    if len(pnl) < 3:
        return

    fig, ax = plt.subplots(figsize=(8, 4))
    n_bins = min(30, max(10, len(pnl) // 3))
    ax.hist(pnl[pnl >= 0], bins=n_bins, color=GREEN, alpha=0.7, label="Wins")
    ax.hist(pnl[pnl <  0], bins=n_bins, color=RED,   alpha=0.7, label="Losses")
    ax.axvline(0,          color=MUTED,  linewidth=0.8)
    ax.axvline(pnl.mean(), color=ACCENT, linewidth=1.5, linestyle="--", label=f"Mean ₹{pnl.mean():,.0f}")
    ax.set_xlabel("P&L (₹)")
    ax.set_ylabel("Frequency")
    ax.set_title("P&L Distribution", color=TEXT, fontsize=12)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

    st.pyplot(fig)
    plt.close(fig)


def rolling_sharpe(equity: pd.Series, window: int = 30):
    if len(equity) < window + 5:
        return

    returns = equity.pct_change().dropna()
    roll_sharpe = returns.rolling(window).apply(
        lambda r: r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else 0
    )

    fig, ax = plt.subplots(figsize=(12, 3))
    ax.plot(roll_sharpe.index, roll_sharpe.values, color=ACCENT, linewidth=1.5)
    ax.axhline(0, color=MUTED, linewidth=0.7, linestyle="--")
    ax.axhline(1, color=GREEN, linewidth=0.7, linestyle="--", alpha=0.5, label="Sharpe = 1")
    ax.fill_between(roll_sharpe.index, 0, roll_sharpe.values,
                    where=roll_sharpe.values >= 0, alpha=0.12, color=GREEN)
    ax.fill_between(roll_sharpe.index, 0, roll_sharpe.values,
                    where=roll_sharpe.values < 0, alpha=0.12, color=RED)
    ax.set_title(f"Rolling {window}-Day Sharpe Ratio", color=TEXT, fontsize=12)
    ax.set_ylabel("Sharpe")
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    fig.autofmt_xdate(rotation=30)

    st.pyplot(fig)
    plt.close(fig)
