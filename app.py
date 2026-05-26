import streamlit as st
import pandas as pd
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from core.signals import enrich
from core.backtester import run_backtest, trades_to_df
from core.metrics import summary
from ui import sidebar, charts, results_table


st.set_page_config(
    page_title="NSE Options Backtester",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* dark background */
.stApp {
    background: #0f1117;
}

/* sidebar */
[data-testid="stSidebar"] {
    background: #13151f;
    border-right: 1px solid #1e2130;
}

/* metric cards */
[data-testid="metric-container"] {
    background: #1a1d27;
    border: 1px solid #252840;
    border-radius: 10px;
    padding: 14px 18px;
}
[data-testid="metric-container"] label {
    color: #8892b0 !important;
    font-size: 0.78rem;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}
[data-testid="metric-container"] [data-testid="metric-value"] {
    color: #e2e8f0 !important;
    font-size: 1.3rem;
    font-weight: 600;
}

/* run button */
.stButton > button {
    background: linear-gradient(135deg, #7c6af7, #a78bfa);
    color: white;
    border: none;
    border-radius: 8px;
    padding: 0.6rem 2.2rem;
    font-size: 1rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    transition: opacity 0.2s;
    width: 100%;
}
.stButton > button:hover {
    opacity: 0.88;
}

/* section headers */
h2, h3 {
    color: #c4c9e2 !important;
}

/* dataframe */
[data-testid="stDataFrame"] {
    border-radius: 8px;
    overflow: hidden;
}

/* tab bar */
[data-baseweb="tab-list"] {
    background: #13151f;
    border-radius: 8px;
    gap: 4px;
    padding: 4px;
}
[data-baseweb="tab"] {
    color: #8892b0;
    border-radius: 6px;
    font-weight: 500;
}
[aria-selected="true"] {
    background: #252840 !important;
    color: #e2e8f0 !important;
}

/* info/warning/success boxes */
.stAlert {
    border-radius: 8px;
}

div[data-testid="stExpander"] {
    background: #1a1d27;
    border: 1px solid #252840;
    border-radius: 8px;
}
</style>
""", unsafe_allow_html=True)


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div style="padding: 1.5rem 0 0.5rem 0;">
    <h1 style="margin:0; font-size:2rem; font-weight:700; color:#e2e8f0;">
        📈 NSE Options Backtester
    </h1>
    <p style="margin:4px 0 0 0; color:#8892b0; font-size:0.95rem;">
        Upload real NSE F&O data · Configure a strategy · Analyse performance
    </p>
</div>
<hr style="border:none; border-top:1px solid #1e2130; margin:1rem 0 1.5rem 0;">
""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────
df, strategy_mod, config = sidebar.render()

if df is None:
    st.markdown("""
    <div style="text-align:center; padding:5rem 2rem;">
        <div style="font-size:3rem;">📂</div>
        <h3 style="color:#8892b0; margin-top:1rem;">Upload your NSE F&O data to get started</h3>
        <p style="color:#6b7280; max-width:480px; margin:0 auto; font-size:0.9rem;">
            Upload a CSV or Excel file from the sidebar. The app expects columns like
            <code>date, symbol, strike, option_type, close, oi, underlying</code> — 
            see the schema guide in the sidebar for full details.
        </p>
        <p style="color:#6b7280; margin-top:1.5rem; font-size:0.85rem;">
            Download NSE bhavcopy data from 
            <a href="https://www.nseindia.com/reports-indices-derivatives-historical-data" target="_blank" style="color:#7c6af7;">
            nseindia.com
            </a>
        </p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()


# ── Run button ────────────────────────────────────────────────────────────────
st.sidebar.markdown("---")
run_btn = st.sidebar.button("▶ Run Backtest", use_container_width=True)

if not run_btn:
    st.markdown("""
    <div style="text-align:center; padding:4rem 2rem;">
        <div style="font-size:2.5rem;">⚙️</div>
        <h3 style="color:#8892b0; margin-top:1rem;">Configure your strategy and hit Run</h3>
        <p style="color:#6b7280; max-width:400px; margin:0 auto; font-size:0.9rem;">
            Adjust the parameters in the sidebar, then click <strong>Run Backtest</strong>.
        </p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()


# ── Backtest Execution ────────────────────────────────────────────────────────
with st.spinner("Running backtest…"):
    try:
        enriched = enrich(df)
        trades, equity = run_backtest(enriched, strategy_mod.run, config)
        trades_df = trades_to_df(trades)
        stats = summary(equity, trades_df, config["capital"])
    except Exception as e:
        st.error(f"Backtest failed: {e}")
        st.exception(e)
        st.stop()

if not trades:
    st.warning(
        "No trades were generated. "
        "Try lowering your thresholds, widening the date range, or checking your data has OI columns."
    )
    st.stop()


# ── Summary Cards ─────────────────────────────────────────────────────────────
st.markdown("### Performance Summary")
results_table.render_summary_cards(stats)

st.markdown("<br>", unsafe_allow_html=True)

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(["📈 Equity Curve", "📅 Monthly Returns", "📊 Trade Analysis", "📋 Trade Log"])

with tab1:
    charts.equity_curve(equity, config["capital"])
    st.markdown("<br>", unsafe_allow_html=True)
    charts.rolling_sharpe(equity)

with tab2:
    charts.monthly_heatmap(equity)

with tab3:
    col_a, col_b = st.columns(2)
    with col_a:
        charts.trade_distribution(trades_df)
    with col_b:
        charts.pnl_histogram(trades_df)

with tab4:
    results_table.render_trade_log(trades_df)
    results_table.render_leg_detail(trades_df, trades)
