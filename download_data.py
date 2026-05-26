"""
Downloads NSE F&O bhavcopy directly from NSE archives.
More reliable than jugaad-data when NSE's main site is down.

Usage:
    python download_data.py              # downloads Jan-Mar 2024 (default)
    python download_data.py 2024-01-01 2024-06-30   # custom range
"""

import os
import sys
import zipfile
import io
import time
import urllib.request
import pandas as pd
from datetime import date, timedelta

# ── Config ────────────────────────────────────────────────────────────────────
START    = date(2024, 1, 1)
END      = date(2024, 3, 31)

if len(sys.argv) == 3:
    START = date.fromisoformat(sys.argv[1])
    END   = date.fromisoformat(sys.argv[2])

RAW_DIR  = os.path.join(os.path.dirname(__file__), "sample_data", "raw")
OUT_FILE = os.path.join(
    os.path.dirname(__file__), "sample_data",
    f"fo_bhavcopy_{START.strftime('%b%Y').lower()}_{END.strftime('%b%Y').lower()}.csv"
)
os.makedirs(RAW_DIR, exist_ok=True)

# NSE archive URL template
URL = "https://archives.nseindia.com/content/historical/DERIVATIVES/{year}/{mon}/fo{dd}{MON}{year}bhav.csv.zip"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Encoding": "gzip, deflate",
    "Accept": "*/*",
    "Connection": "keep-alive",
}

# ── Download loop ─────────────────────────────────────────────────────────────
print(f"Downloading NSE F&O bhavcopy {START} to {END}")
print(f"Source : NSE Archives (archives.nseindia.com)")
print(f"Output : {OUT_FILE}\n")

ok, skip, fail = 0, 0, 0
d = START

while d <= END:
    if d.weekday() >= 5:
        d += timedelta(days=1)
        continue

    fname = f"fo{d.strftime('%d%b%Y').upper()}bhav.csv"
    fpath = os.path.join(RAW_DIR, fname)

    if os.path.exists(fpath):
        print(f"  CACHED  {d}")
        ok += 1
        d += timedelta(days=1)
        continue

    url = URL.format(
        year=d.year,
        mon=d.strftime("%b").upper(),
        MON=d.strftime("%b").upper(),
        dd=d.strftime("%d"),
    )

    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw_bytes = resp.read()

        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as z:
            csv_name = z.namelist()[0]
            with z.open(csv_name) as f:
                content = f.read()

        with open(fpath, "wb") as f:
            f.write(content)

        print(f"  OK      {d}")
        ok += 1
        time.sleep(0.3)   # be nice to NSE servers

    except urllib.error.HTTPError as e:
        if e.code == 404:
            print(f"  HOLIDAY {d}")
            skip += 1
        else:
            print(f"  FAIL    {d}  (HTTP {e.code})")
            fail += 1
    except Exception as e:
        print(f"  FAIL    {d}  ({type(e).__name__}: {e})")
        fail += 1

    d += timedelta(days=1)

print(f"\nDone -- {ok} downloaded/cached, {skip} holidays, {fail} failed")

# ── Merge all CSVs ────────────────────────────────────────────────────────────
files = sorted(f for f in os.listdir(RAW_DIR) if f.endswith(".csv"))
if not files:
    print("No files found to merge. NSE servers may be down, try again later.")
    sys.exit(1)

print(f"\nMerging {len(files)} files...")
dfs = []
for f in files:
    try:
        dfs.append(pd.read_csv(os.path.join(RAW_DIR, f)))
    except Exception as e:
        print(f"  Skipping {f}: {e}")

if not dfs:
    print("Could not read any files.")
    sys.exit(1)

merged = pd.concat(dfs, ignore_index=True)
merged.columns = merged.columns.str.strip()

print(f"Total rows : {len(merged):,}")
print(f"Columns    : {list(merged.columns)}\n")
print(merged.head(3).to_string())

merged.to_csv(OUT_FILE, index=False)
print(f"\nSaved: {OUT_FILE}")
print("Upload this file in the Streamlit sidebar to start backtesting.")
