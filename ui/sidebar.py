import streamlit as st
import pandas as pd
from core.data_loader import load_file, validate_and_normalize, get_date_range, SCHEMA_GUIDE
from strategies import pcr_reversal, oi_surge, vwap_crossover, multi_leg


STRATEGIES = {
    "PCR Reversal":     pcr_reversal,
    "OI Surge":         oi_surge,
    "VWAP Crossover":   vwap_crossover,
    "Multi-Leg":        multi_leg,
}


def render():
    st.sidebar.markdown("## NSE Options Backtester")
    st.sidebar.markdown("---")

    # ── Data Upload ───────────────────────────────────────────────────────────
    st.sidebar.markdown("### 📂 Data")
    uploaded = st.sidebar.file_uploader(
        "Upload NSE F&O data (CSV or Excel)",
        type=["csv", "xlsx", "xls"],
        help="Needs columns: date, symbol, strike, option_type, open, high, low, close, volume, oi, underlying"
    )

    with st.sidebar.expander("📋 Schema guide"):
        st.markdown(SCHEMA_GUIDE)

    df = None
    load_error = None

    if uploaded is not None:
        try:
            raw, info = load_file(uploaded)
            df = validate_and_normalize(raw)
            freq = df.attrs.get("freq", "unknown")
            dropped = df.attrs.get("n_dropped", 0)
            st.sidebar.success(f"✅ Loaded {len(df):,} rows ({freq} data)")
            if dropped > 0:
                st.sidebar.warning(f"Dropped {dropped} rows with missing OHLC values.")
        except Exception as e:
            load_error = str(e)
            st.sidebar.error(f"❌ {load_error}")

    if df is None:
        return None, None, None

    st.sidebar.markdown("---")

    # ── Date Range ────────────────────────────────────────────────────────────
    st.sidebar.markdown("### 📅 Date Range")
    min_date, max_date = get_date_range(df)
    col1, col2 = st.sidebar.columns(2)
    start = col1.date_input("From", value=min_date.date(), min_value=min_date.date(), max_value=max_date.date())
    end   = col2.date_input("To",   value=max_date.date(), min_value=min_date.date(), max_value=max_date.date())

    # ── Symbol Filter ─────────────────────────────────────────────────────────
    symbols = sorted(df["symbol"].unique().tolist())
    # strip to underlying names if possible (e.g. NIFTY from NIFTY24JAN21000CE)
    # TODO: smarter underlying extraction based on suffix patterns
    selected_syms = st.sidebar.multiselect(
        "Filter symbols (optional)", options=symbols,
        help="Leave blank to include all symbols"
    )
    if selected_syms:
        df = df[df["symbol"].isin(selected_syms)].copy()

    # apply date filter
    df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))].copy()
    df.attrs["freq"] = df.attrs.get("freq", "daily")  # preserve freq after filter

    st.sidebar.markdown("---")

    # ── Strategy ──────────────────────────────────────────────────────────────
    st.sidebar.markdown("### 🎯 Strategy")
    strategy_name = st.sidebar.selectbox("Select strategy", list(STRATEGIES.keys()))
    strategy_mod  = STRATEGIES[strategy_name]

    with st.sidebar.expander("ℹ️ About this strategy"):
        st.markdown(strategy_mod.DESCRIPTION)

    config = dict(strategy_mod.DEFAULT_CONFIG)

    # ── Strategy-Specific Parameters ─────────────────────────────────────────
    st.sidebar.markdown("### ⚙️ Parameters")

    if strategy_name == "PCR Reversal":
        config["pcr_upper"] = st.sidebar.slider("PCR upper threshold (buy CE above)",   0.8, 2.0, float(config["pcr_upper"]), 0.05)
        config["pcr_lower"] = st.sidebar.slider("PCR lower threshold (buy PE below)",   0.3, 1.2, float(config["pcr_lower"]), 0.05)

    elif strategy_name == "OI Surge":
        config["oi_surge_pct"] = st.sidebar.slider("OI surge threshold (%)", 5.0, 100.0, float(config["oi_surge_pct"]), 5.0)

    elif strategy_name == "VWAP Crossover":
        freq = df.attrs.get("freq", "daily")
        if freq != "intraday":
            st.sidebar.warning("⚠️ VWAP Crossover works best on intraday data. Your dataset looks like daily data — signals may not be meaningful.")

    elif strategy_name == "Multi-Leg":
        config["spread_type"] = st.sidebar.selectbox("Spread type", multi_leg.SPREADS)

    # ── Common Parameters ─────────────────────────────────────────────────────
    st.sidebar.markdown("### 💰 Execution")
    config["capital"]   = st.sidebar.number_input("Initial capital (₹)", 100_000, 10_000_000, int(config["capital"]), 50_000)
    config["lot_size"]  = st.sidebar.number_input("Lot size", 1, 1000, int(config["lot_size"]), 1)
    config["lots"]      = st.sidebar.number_input("Lots per trade", 1, 50, int(config.get("lots", 1)), 1)
    config["sl_pct"]    = st.sidebar.slider("Stop loss (% of premium)", 5.0, 80.0, float(config["sl_pct"]), 5.0)
    config["tp_pct"]    = st.sidebar.slider("Take profit (% of premium)", 10.0, 200.0, float(config["tp_pct"]), 5.0)
    config["brokerage"] = st.sidebar.number_input("Brokerage per order (₹)", 0, 500, int(config["brokerage"]), 5,
                                                    help="Zerodha charges ₹20 flat per order")

    return df, strategy_mod, config
