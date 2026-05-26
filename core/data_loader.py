import pandas as pd
import numpy as np
from typing import Tuple, Optional


# columns we absolutely need — mapped to all the names NSE/brokers tend to use
REQUIRED = {
    "date":        ["date", "Date", "DATE", "timestamp", "Timestamp", "TIMESTAMP"],
    "symbol":      ["symbol", "Symbol", "SYMBOL", "ticker", "Ticker"],
    "strike":      ["strike", "Strike", "STRIKE", "strike_price", "StrikePrice", "STRIKE_PR"],
    "option_type": ["option_type", "OptionType", "type", "Type", "CE_PE", "call_put", "OPTION_TYP"],
    "open":        ["open", "Open", "OPEN"],
    "high":        ["high", "High", "HIGH"],
    "low":         ["low", "Low", "LOW"],
    "close":       ["close", "Close", "CLOSE", "ltp", "LTP"],
    "volume":      ["volume", "Volume", "VOLUME", "vol", "CONTRACTS"],
    "oi":          ["oi", "OI", "open_interest", "OpenInterest", "open interest", "OPEN_INT"],
    "underlying":  ["underlying", "Underlying", "spot", "Spot", "spot_price", "index_price"],
}

OPTIONAL = {
    "iv":     ["iv", "IV", "implied_vol", "ImpliedVol", "implied_volatility"],
    "expiry": ["expiry", "Expiry", "EXPIRY", "expiry_date", "ExpiryDate"],
    "delta":  ["delta", "Delta"],
    "gamma":  ["gamma", "Gamma"],
}


class DataError(Exception):
    pass


def _find_col(df, aliases):
    for a in aliases:
        if a in df.columns:
            return a
    return None


def _map_columns(df):
    found, missing = {}, []
    for name, aliases in REQUIRED.items():
        col = _find_col(df, aliases)
        if col:
            found[name] = col
        else:
            missing.append(name)
    for name, aliases in OPTIONAL.items():
        col = _find_col(df, aliases)
        if col:
            found[name] = col
    return found, missing


def load_file(uploaded_file):
    name = uploaded_file.name.lower()
    try:
        if name.endswith(".csv"):
            raw = pd.read_csv(uploaded_file)
        elif name.endswith((".xlsx", ".xls")):
            raw = pd.read_excel(uploaded_file, engine="openpyxl")
        else:
            raise DataError("Only CSV and Excel files are supported.")
    except DataError:
        raise
    except Exception as e:
        raise DataError(f"Could not read the file: {e}")

    return raw, {"rows": len(raw), "columns": list(raw.columns), "file": uploaded_file.name}


def validate_and_normalize(raw: pd.DataFrame) -> pd.DataFrame:
    col_map, missing = _map_columns(raw)
    if missing:
        raise DataError(
            f"Missing columns: {missing}\n"
            f"Your file has: {list(raw.columns)}\n"
            "Check the schema guide in the sidebar."
        )

    reverse = {v: k for k, v in col_map.items()}
    df = raw.rename(columns=reverse)

    # parse dates — try a few formats
    try:
        df["date"] = pd.to_datetime(df["date"], infer_datetime_format=True)
    except Exception:
        raise DataError(
            "Couldn't parse the date column. "
            "Expected formats: YYYY-MM-DD, DD-MM-YYYY, or DD/MM/YYYY HH:MM"
        )

    for col in ["strike", "open", "high", "low", "close", "volume", "oi", "underlying"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # normalize CE/PE — some files say "CALL", some "C", etc.
    df["option_type"] = (
        df["option_type"].astype(str).str.strip().str.upper()
        .map({"CE": "CE", "PE": "PE", "CALL": "CE", "PUT": "PE", "C": "CE", "P": "PE"})
    )
    bad = df["option_type"].isna().sum()
    if bad > 0:
        raise DataError(f"{bad} rows have unrecognized option_type. Expected CE or PE.")

    before = len(df)
    df = df.dropna(subset=["open", "high", "low", "close", "underlying"])
    dropped = before - len(df)

    df = df.sort_values("date").reset_index(drop=True)

    # stash some metadata we'll need later
    df.attrs["freq"] = _guess_freq(df)
    df.attrs["n_dropped"] = dropped
    df.attrs["symbols"] = df["symbol"].unique().tolist()

    return df


def _guess_freq(df):
    diffs = df["date"].diff().dropna()
    if diffs.empty:
        return "unknown"
    med = diffs.median().total_seconds() / 60  # minutes
    if med < 60:
        return "intraday"
    elif med <= 1440:
        return "daily"
    return "weekly"


def get_date_range(df) -> Tuple:
    return df["date"].min(), df["date"].max()


def filter_data(df, symbol=None, start=None, end=None, option_type=None):
    mask = pd.Series(True, index=df.index)
    if symbol:
        mask &= df["symbol"] == symbol
    if start:
        mask &= df["date"] >= start
    if end:
        mask &= df["date"] <= end
    if option_type:
        mask &= df["option_type"] == option_type
    return df[mask].copy()


# shown in the sidebar "schema guide" expander
SCHEMA_GUIDE = """
**Required columns**

| Column | Description | Example |
|---|---|---|
| `date` | Trade date (datetime for intraday) | `2024-01-15` |
| `symbol` | Contract symbol | `NIFTY24JAN21000CE` |
| `strike` | Strike price | `21000` |
| `option_type` | CE or PE | `CE` |
| `open` / `high` / `low` / `close` | OHLC | `145.5` |
| `volume` | Volume | `12500` |
| `oi` | Open interest | `450000` |
| `underlying` | Index spot price | `21150.60` |

**Optional**

`expiry`, `iv`, `delta`, `gamma`

Download NSE bhavcopy: [nseindia.com](https://www.nseindia.com/reports-indices-derivatives-historical-data)
"""
