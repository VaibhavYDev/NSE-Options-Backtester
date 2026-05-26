import pandas as pd
import numpy as np
from scipy.stats import norm


# ── PCR ───────────────────────────────────────────────────────────────────────

def compute_pcr(df, method="oi"):
    col = "oi" if method == "oi" else "volume"
    grp = df.groupby(["date", "option_type"])[col].sum().unstack(fill_value=0)
    if "PE" not in grp.columns:
        grp["PE"] = 0.0
    if "CE" not in grp.columns:
        grp["CE"] = 0.0
    pcr = grp["PE"] / grp["CE"].replace(0, np.nan)
    pcr.name = "pcr"
    return pcr


def add_pcr(df, method="oi"):
    pcr = compute_pcr(df, method).reset_index()
    return df.merge(pcr, on="date", how="left")


# ── OI change ─────────────────────────────────────────────────────────────────

def compute_oi_change(df, window=1):
    df = df.copy().sort_values(["symbol", "date"])
    df["oi_prev"] = df.groupby("symbol")["oi"].shift(window)
    df["oi_change_pct"] = (df["oi"] - df["oi_prev"]) / df["oi_prev"].replace(0, np.nan) * 100
    return df


def flag_oi_surge(df, threshold=20.0):
    if "oi_change_pct" not in df.columns:
        df = compute_oi_change(df)
    df["oi_surge"] = df["oi_change_pct"].abs() >= threshold
    return df


# ── VWAP ─────────────────────────────────────────────────────────────────────
# NOTE: this only makes sense on intraday data (minute bars ideally).
# If you're running on daily data the VWAP will just equal the typical price
# for that day which is basically useless. The app will warn you about this.

def compute_vwap(df):
    df = df.copy().sort_values("date")
    df["_day"] = df["date"].dt.date
    df["_tp"] = (df["high"] + df["low"] + df["close"]) / 3
    df["_tpv"] = df["_tp"] * df["volume"]
    df["_cum_tpv"] = df.groupby(["symbol", "_day"])["_tpv"].cumsum()
    df["_cum_vol"] = df.groupby(["symbol", "_day"])["volume"].cumsum()
    df["vwap"] = df["_cum_tpv"] / df["_cum_vol"].replace(0, np.nan)
    df.drop(columns=["_day", "_tp", "_tpv", "_cum_tpv", "_cum_vol"], inplace=True)
    return df


def compute_underlying_vwap(df):
    # use underlying price + aggregate volume as a proxy
    df = df.copy().sort_values("date")
    df["_day"] = df["date"].dt.date
    df["_tpv"] = df["underlying"] * df["volume"]
    cum_tpv = df.groupby("_day")["_tpv"].cumsum()
    cum_vol = df.groupby("_day")["volume"].cumsum()
    df["underlying_vwap"] = cum_tpv / cum_vol.replace(0, np.nan)
    df.drop(columns=["_day", "_tpv"], inplace=True)
    return df


# ── IV Rank ───────────────────────────────────────────────────────────────────

def compute_iv_rank(df, window=252):
    if "iv" not in df.columns:
        return df
    df = df.copy().sort_values(["symbol", "date"])
    roll_min = df.groupby("symbol")["iv"].transform(lambda x: x.rolling(window, min_periods=20).min())
    roll_max = df.groupby("symbol")["iv"].transform(lambda x: x.rolling(window, min_periods=20).max())
    df["iv_rank"] = (df["iv"] - roll_min) / (roll_max - roll_min).replace(0, np.nan) * 100
    return df


# ── Black-Scholes Greeks (quick approximation) ───────────────────────────────
# Nothing fancy — just vanilla BS. Good enough for backtesting purposes.

def _d1(S, K, T, r, sigma):
    return (np.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))


def bs_delta(S, K, T, r, sigma, otype="CE"):
    if T <= 0 or sigma <= 0:
        return 0.0
    d1 = _d1(S, K, T, r, sigma)
    return norm.cdf(d1) if otype == "CE" else norm.cdf(d1) - 1


def bs_gamma(S, K, T, r, sigma):
    if T <= 0 or sigma <= 0:
        return 0.0
    d1 = _d1(S, K, T, r, sigma)
    return norm.pdf(d1) / (S * sigma * np.sqrt(T))


def bs_theta(S, K, T, r, sigma, otype="CE"):
    if T <= 0 or sigma <= 0:
        return 0.0
    d1 = _d1(S, K, T, r, sigma)
    d2 = d1 - sigma * np.sqrt(T)
    base = -(S * norm.pdf(d1) * sigma) / (2 * np.sqrt(T))
    if otype == "CE":
        return (base - r * K * np.exp(-r * T) * norm.cdf(d2)) / 365
    return (base + r * K * np.exp(-r * T) * norm.cdf(-d2)) / 365


def add_greeks(df, rfr=0.065):
    if "iv" not in df.columns or "expiry" not in df.columns:
        return df
    df = df.copy()
    df["expiry"] = pd.to_datetime(df["expiry"], errors="coerce")
    df["T"] = (df["expiry"] - df["date"]).dt.days / 365.0
    df["T"] = df["T"].clip(lower=1 / 365)
    sig = df["iv"] / 100

    df["bs_delta"] = [
        bs_delta(row.underlying, row.strike, row.T, rfr, sig[i], row.option_type)
        if pd.notna(row.T) and pd.notna(sig[i]) else np.nan
        for i, row in df.iterrows()
    ]
    df["bs_gamma"] = [
        bs_gamma(row.underlying, row.strike, row.T, rfr, sig[i])
        if pd.notna(row.T) and pd.notna(sig[i]) else np.nan
        for i, row in df.iterrows()
    ]
    return df


# ── Strike helpers ────────────────────────────────────────────────────────────

def get_atm_strike(spot, strikes):
    arr = np.array(strikes)
    return float(arr[np.argmin(np.abs(arr - spot))])


def get_strikes_near_atm(spot, strikes, n=6):
    arr = np.array(sorted(strikes))
    return sorted(arr[np.argsort(np.abs(arr - spot))[:n]].tolist())
