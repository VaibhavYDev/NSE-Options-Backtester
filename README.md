# NSE Options Backtester 📈

![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35%2B-FF4B4B?logo=streamlit&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-2.x-150458?logo=pandas&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

A full backtesting engine for NSE F&O options strategies built with Streamlit. Upload your historical bhavcopy data, configure a strategy with entry/exit rules, run the simulation, and get a complete performance breakdown — P&L curve, win rate, max drawdown, Sharpe ratio, and more.

---

## Features

- **4 built-in strategies** — PCR Reversal, OI Surge, VWAP Crossover, Multi-Leg spreads
- **Multi-leg support** — Bull Call Spread, Bear Put Spread, Iron Condor, Straddle
- **Full metrics suite** — Sharpe, CAGR, Max Drawdown, Calmar, Win Rate, Profit Factor
- **Zerodha-style brokerage** — flat ₹20 per order baked into P&L
- **Smart data loader** — auto-detects column names from any NSE bhavcopy format
- **Dark-themed UI** — equity curve, monthly return heatmap, trade distribution charts
- **Export** — download the full trade log as CSV

---

## Screenshots

> Upload data → configure strategy → run → get results

| Equity Curve + Drawdown | Monthly Returns Heatmap |
|---|---|
| Equity curve with green/red fill and drawdown panel below | Monthly P&L heatmap coloured red to green |

| Trade P&L Bar Chart | Trade Log Table |
|---|---|
| Per-trade P&L bars coloured by win/loss | Sortable trade log with export button |

---

## Quick Start

```bash
git clone https://github.com/yourusername/nse-options-backtester.git
cd nse-options-backtester
pip install -r requirements.txt
streamlit run app.py
```

App opens at **http://localhost:8501**

---

## Getting NSE F&O Data

NSE's main website can be unreliable. Here are reliable alternatives to download historical F&O bhavcopy data:

### Option 1 — NSE Archives (direct, no login)
NSE archives are usually up even when the main site is down:
```
https://archives.nseindia.com/content/historical/DERIVATIVES/{YEAR}/{MONTH}/fo{DD}{MON}{YYYY}bhav.csv.zip
```
Example for 15 Jan 2024:
```
https://archives.nseindia.com/content/historical/DERIVATIVES/2024/JAN/fo15JAN2024bhav.csv.zip
```

### Option 2 — NSE Data via Unofficial Mirror
- **Jugaad Trader**: https://jugaadtrader.com/nse-bhavcopy-downloader  
  Downloads bhavcopy in bulk with date range selection.

### Option 3 — Broker APIs (free, no scraping needed)
| Broker | API | Notes |
|---|---|---|
| Zerodha | [Kite Connect](https://kite.trade/) | ₹2000/month, best data quality |
| Upstox | [Upstox API v2](https://upstox.com/developer/api-documentation/) | Free with account |
| Angel One | [Smart API](https://smartapi.angelbroking.com/) | Free with account |
| Fyers | [Fyers API v3](https://myapi.fyers.in/) | Free with account |

### Option 4 — Python Libraries
```bash
pip install jugaad-data      # NSE bhavcopy downloader
pip install nsepy            # older but works for historical data
```

Using `jugaad-data`:
```python
from jugaad_data.nse import bhavcopy_save
bhavcopy_save("2024-01-01", "2024-03-31", "FO", "./sample_data/")
```

---

## Data Format

Your CSV/Excel file needs these columns (column names are flexible — the app auto-maps them):

| Column | Description | Example |
|---|---|---|
| `date` | Trade date or datetime | `2024-01-15` |
| `symbol` | Contract symbol | `NIFTY24JAN21000CE` |
| `strike` | Strike price | `21000` |
| `option_type` | CE or PE | `CE` |
| `open` / `high` / `low` / `close` | OHLC prices | `155.75` |
| `volume` | Volume traded | `12500` |
| `oi` | Open interest | `450000` |
| `underlying` | Index spot price | `21150.60` |

Optional: `expiry`, `iv`, `delta`, `gamma`

See [`sample_data/SCHEMA_TEMPLATE.csv`](sample_data/SCHEMA_TEMPLATE.csv) for a working example.

---

## Strategies

### PCR Reversal
Trades mean-reversion at extreme Put-Call Ratio readings.
- PCR > upper threshold → buy ATM CE (market too bearish = reversal likely)
- PCR < lower threshold → buy ATM PE (market too bullish = reversal likely)

### OI Surge
Enters when Open Interest jumps sharply on a strike — signals fresh positioning.
- OI change % > threshold → enter in direction of underlying move

### VWAP Crossover
> ⚠️ Needs intraday data (5-min or 15-min bars)

- Underlying crosses above VWAP → buy ATM CE  
- Underlying crosses below VWAP → buy ATM PE

### Multi-Leg Spreads
| Spread | Structure |
|---|---|
| Bull Call Spread | Buy ATM CE + Sell OTM CE |
| Bear Put Spread | Buy ATM PE + Sell OTM PE |
| Iron Condor | Sell OTM CE + OTM PE, buy further OTM wings |
| Straddle | Sell ATM CE + ATM PE |

---

## Project Structure

```
nse-options-backtester/
├── app.py                      # Streamlit entrypoint
├── requirements.txt
├── README.md
├── LICENSE
│
├── core/
│   ├── data_loader.py          # CSV/Excel ingestion and validation
│   ├── indicators.py           # PCR, OI surge, VWAP, IV Rank, Greeks
│   ├── signals.py              # Composable AND/OR rule engine
│   ├── backtester.py           # Simulation loop, multi-leg P&L
│   └── metrics.py              # Sharpe, drawdown, CAGR, win rate, etc.
│
├── strategies/
│   ├── pcr_reversal.py
│   ├── oi_surge.py
│   ├── vwap_crossover.py
│   └── multi_leg.py
│
├── ui/
│   ├── sidebar.py              # Upload + strategy config controls
│   ├── charts.py               # All Matplotlib charts
│   └── results_table.py        # Trade log table + metric cards
│
└── sample_data/
    └── SCHEMA_TEMPLATE.csv     # Column format reference
```

---

## Tech Stack

| Library | Use |
|---|---|
| Streamlit | Web UI |
| Pandas | Data manipulation |
| NumPy | Numerical computation |
| Matplotlib | Charts |
| Seaborn | Monthly heatmap |
| SciPy | Black-Scholes Greeks |

---

## Disclaimer

This is a research and educational tool. Past backtested performance does not guarantee future results. Do your own analysis before trading real money.

---

## License

MIT — use it, fork it, build on it.
