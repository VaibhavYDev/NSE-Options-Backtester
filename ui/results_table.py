import streamlit as st
import pandas as pd


def render_summary_cards(stats: dict):
    # lay out the summary stats as metric cards — 5 per row
    items = list(stats.items())
    rows = [items[i:i+5] for i in range(0, len(items), 5)]
    for row in rows:
        cols = st.columns(len(row))
        for col, (label, val) in zip(cols, row):
            col.metric(label, val)


def render_trade_log(trades_df: pd.DataFrame):
    if trades_df.empty:
        st.info("No trades were generated. Try relaxing your thresholds or widening the date range.")
        return

    st.markdown("### Trade Log")

    # colour P&L column green/red — can't do it natively in st.dataframe so we use
    # a style function
    display = trades_df.copy()
    display["entry_date"] = pd.to_datetime(display["entry_date"]).dt.strftime("%Y-%m-%d")
    display["exit_date"]  = pd.to_datetime(display["exit_date"]).dt.strftime("%Y-%m-%d")
    display["pnl"]        = display["pnl"].apply(lambda x: f"₹{x:,.0f}")
    display["win"]        = display["win"].map({True: "✅", False: "❌"})
    display = display.rename(columns={
        "strategy":   "Strategy",
        "entry_date": "Entry",
        "exit_date":  "Exit",
        "duration":   "Days",
        "legs":       "Legs",
        "pnl":        "P&L",
        "win":        "Win",
        "notes":      "Notes",
    })

    st.dataframe(display, use_container_width=True, hide_index=True)

    # export button
    csv = trades_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download trade log (CSV)",
        data=csv,
        file_name="nse_backtest_trades.csv",
        mime="text/csv",
    )


def render_leg_detail(trades_df: pd.DataFrame, raw_trades: list):
    # show individual leg breakdown on demand
    if not raw_trades:
        return

    with st.expander("🔍 Leg-level detail"):
        rows = []
        for t in raw_trades:
            for l in t.legs:
                rows.append({
                    "Strategy":   t.strategy,
                    "Entry Date": t.entry_date,
                    "Strike":     l.strike,
                    "Type":       l.option_type,
                    "Action":     l.action,
                    "Entry Px":   f"₹{l.entry_price:.2f}",
                    "Exit Px":    f"₹{l.exit_price:.2f}",
                    "Leg P&L":    f"₹{l.pnl():,.0f}",
                })
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
