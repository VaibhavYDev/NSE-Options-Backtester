"""
Preprocesses raw NSE F&O bhavcopy into the format the backtester expects.

NSE bhavcopy has mixed instruments (FUTIDX, OPTIDX, FUTSTK, OPTSTK).
This script:
  1. Extracts underlying price from nearest-expiry futures (FUTIDX/FUTSTK)
  2. Filters to options only (OPTIDX/OPTSTK), drops CE_PE == XX rows
  3. Renames columns to the app's schema
  4. Saves a clean CSV ready to upload

Usage:
    python preprocess_bhavcopy.py sample_data/fo_bhavcopy_jan2024_mar2024.csv
"""

import sys
import os
import pandas as pd

if len(sys.argv) < 2:
    print("Usage: python preprocess_bhavcopy.py <path_to_bhavcopy.csv>")
    print("Example: python preprocess_bhavcopy.py sample_data/fo_bhavcopy_jan2024_mar2024.csv")
    sys.exit(1)

IN_FILE  = sys.argv[1]
OUT_FILE = IN_FILE.replace(".csv", "_clean.csv")

print(f"Reading: {IN_FILE}")
df = pd.read_csv(IN_FILE)
df.columns = df.columns.str.strip()

# drop the empty trailing column NSE adds
df = df.drop(columns=[c for c in df.columns if "Unnamed" in c], errors="ignore")

print(f"Raw rows: {len(df):,}  |  Instruments: {df['INSTRUMENT'].unique().tolist()}")

# ── Step 1: get underlying price from futures ─────────────────────────────────
# use nearest expiry futures CLOSE as the spot proxy per symbol per date
futures = df[df["INSTRUMENT"].isin(["FUTIDX", "FUTSTK"])].copy()
futures["EXPIRY_DT"] = pd.to_datetime(futures["EXPIRY_DT"], dayfirst=True, errors="coerce")
futures["TIMESTAMP"] = pd.to_datetime(futures["TIMESTAMP"], dayfirst=True, errors="coerce")

# nearest expiry per symbol per date
futures = futures.sort_values(["SYMBOL", "TIMESTAMP", "EXPIRY_DT"])
nearest_fut = (
    futures.groupby(["SYMBOL", "TIMESTAMP"])
    .first()
    .reset_index()[["SYMBOL", "TIMESTAMP", "CLOSE"]]
    .rename(columns={"CLOSE": "underlying"})
)

print(f"Futures rows for underlying: {len(nearest_fut):,}")

# ── Step 2: filter to options only ───────────────────────────────────────────
opts = df[df["INSTRUMENT"].isin(["OPTIDX", "OPTSTK"])].copy()
opts = opts[opts["OPTION_TYP"].isin(["CE", "PE"])]      # drop XX (futures-style rows)

print(f"Options rows: {len(opts):,}")

# ── Step 3: parse dates ───────────────────────────────────────────────────────
opts["TIMESTAMP"]  = pd.to_datetime(opts["TIMESTAMP"],  dayfirst=True, errors="coerce")
opts["EXPIRY_DT"]  = pd.to_datetime(opts["EXPIRY_DT"],  dayfirst=True, errors="coerce")

# ── Step 4: merge underlying price ────────────────────────────────────────────
opts = opts.merge(nearest_fut, on=["SYMBOL", "TIMESTAMP"], how="left")

missing_underlying = opts["underlying"].isna().sum()
if missing_underlying > 0:
    print(f"Warning: {missing_underlying:,} rows could not get underlying price (filled with CLOSE as fallback)")
    opts["underlying"] = opts["underlying"].fillna(opts["CLOSE"])

# ── Step 5: rename to app schema ─────────────────────────────────────────────
opts = opts.rename(columns={
    "TIMESTAMP":  "date",
    "SYMBOL":     "symbol",
    "EXPIRY_DT":  "expiry",
    "STRIKE_PR":  "strike",
    "OPTION_TYP": "option_type",
    "OPEN":       "open",
    "HIGH":       "high",
    "LOW":        "low",
    "CLOSE":      "close",
    "OPEN_INT":   "oi",
    "CHG_IN_OI":  "oi_change",
    "CONTRACTS":  "volume",
})

# keep only what the app needs
keep = ["date", "symbol", "expiry", "strike", "option_type",
        "open", "high", "low", "close", "volume", "oi", "oi_change", "underlying"]
opts = opts[[c for c in keep if c in opts.columns]]

opts = opts.sort_values(["date", "symbol", "strike"]).reset_index(drop=True)

print(f"\nClean rows : {len(opts):,}")
print(f"Date range : {opts['date'].min().date()} to {opts['date'].max().date()}")
print(f"Symbols    : {sorted(opts['symbol'].unique().tolist())[:10]} ...")
print(f"\nSample:")
print(opts.head(5).to_string())

opts.to_csv(OUT_FILE, index=False)
print(f"\nSaved: {OUT_FILE}")
print("Upload this file in the Streamlit sidebar.")
