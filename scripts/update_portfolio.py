#!/usr/bin/env python3
"""Rebuild data/portfolio.json from data/positions.csv and the latest share prices.

How it works
  1. data/positions.csv is the only file edited by hand: one row per position.
  2. This script looks up the latest price for each row (Yahoo Finance first,
     Stooq as a backup), works out return and profit or loss, and writes
     data/portfolio.json.
  3. portfolio.html reads data/portfolio.json and draws the page.

Rules
  - Return is the share price change only, in the share's own currency.
    No dividends, costs or currency moves.
  - A short makes money when the price falls: (entry - price) / entry.
  - Profit or loss = capital x return, in the portfolio currency.

Run by .github/workflows/update-portfolio.yml. To run by hand: python3 scripts/update_portfolio.py
Uses the Python standard library only.
"""
import csv
import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
POSITIONS = ROOT / "data" / "positions.csv"
OUTPUT = ROOT / "data" / "portfolio.json"

START_CAPITAL = 1_000_000
PORTFOLIO_CURRENCY = "USD"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def yahoo(symbol):
    """Latest price, its time (UTC) and currency from Yahoo Finance."""
    last_error = None
    for host in ("query1", "query2"):
        try:
            data = json.loads(fetch(f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?range=5d&interval=1d"))
            meta = data["chart"]["result"][0]["meta"]
            price, currency = float(meta["regularMarketPrice"]), meta["currency"]
            when = dt.datetime.fromtimestamp(int(meta["regularMarketTime"]), dt.timezone.utc)
            if currency == "GBp":  # London shares are quoted in pence
                price, currency = price / 100, "GBP"
            return price, when, currency
        except Exception as error:  # try the second host before giving up
            last_error = error
    raise last_error


def stooq(symbol):
    """Backup source. Stooq gives no currency and reports Warsaw time."""
    rows = list(csv.DictReader(fetch(f"https://stooq.com/q/l/?s={symbol}&f=sd2t2ohlcv&h&e=csv").splitlines()))
    row = rows[0]
    price = float(row["Close"])
    when = dt.datetime.fromisoformat(f"{row['Date']}T{row['Time']}").replace(tzinfo=ZoneInfo("Europe/Warsaw"))
    if symbol.lower().endswith(".uk"):  # London shares are quoted in pence
        price = price / 100
    return price, when.astimezone(dt.timezone.utc), None


def latest_price(row):
    """Return (price, time) for one position, or None if every source fails."""
    for source, symbol in ((yahoo, row["yahoo_symbol"]), (stooq, row["stooq_symbol"])):
        if not symbol:
            continue
        try:
            price, when, currency = source(symbol)
            if currency and currency != row["currency"]:
                raise ValueError(f"price is in {currency}, positions.csv says {row['currency']}")
            if not price > 0:
                raise ValueError(f"bad price {price}")
            return price, when
        except Exception as error:
            print(f"WARNING {row['ticker']}: {source.__name__} {symbol} failed: {error}", file=sys.stderr)
    return None


def build(rows, prices):
    """Work out every figure the page shows. prices maps ticker -> (price, time)."""
    positions = []
    for row in rows:
        price, when = prices[row["ticker"]]
        entry_price, capital = float(row["entry_price"]), float(row["capital"])
        entry_date = dt.date.fromisoformat(row["entry_date"])
        view = row["view"].strip().capitalize()
        if view not in ("Long", "Short"):
            raise ValueError(f"{row['ticker']}: view must be Long or Short")
        direction = 1 if view == "Long" else -1
        ret = direction * (price - entry_price) / entry_price
        positions.append({
            "name": row["name"], "ticker": row["ticker"], "view": view,
            "entry_date": entry_date.isoformat(), "entry_price": entry_price, "currency": row["currency"],
            "price": round(price, 4), "price_time": when.strftime("%Y-%m-%dT%H:%MZ"),
            "days_held": (when.date() - entry_date).days,
            "return_pct": round(ret * 100, 1),
            "capital": round(capital), "weight_pct": round(capital / START_CAPITAL * 100, 1),
            "pnl": round(capital * ret),
            "intro": row.get("intro", "").strip(), "writeup": row.get("writeup", "").strip(),
        })
    pnl = sum(p["pnl"] for p in positions)
    long_capital = sum(p["capital"] for p in positions if p["view"] == "Long")
    short_capital = sum(p["capital"] for p in positions if p["view"] == "Short")
    return {
        "currency": PORTFOLIO_CURRENCY, "start_capital": START_CAPITAL,
        "updated": max(p["price_time"] for p in positions),
        "value": START_CAPITAL + pnl, "pnl": pnl, "pnl_pct": round(pnl / START_CAPITAL * 100, 1),
        "invested": long_capital + short_capital,
        "longs": sum(p["view"] == "Long" for p in positions), "shorts": sum(p["view"] == "Short" for p in positions),
        "ahead": sum(p["pnl"] > 0 for p in positions),
        "gross_pct": round((long_capital + short_capital) / START_CAPITAL * 100, 1),
        "net_pct": round((long_capital - short_capital) / START_CAPITAL * 100, 1),
        "cash_pct": round((START_CAPITAL - long_capital - short_capital) / START_CAPITAL * 100, 1),
        "positions": positions,
    }


def main():
    with open(POSITIONS, newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("ticker", "").strip()]
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {"positions": []}
    old_prices = {p["ticker"]: (p["price"], dt.datetime.strptime(p["price_time"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc))
                  for p in old["positions"]}
    prices, failed = {}, []
    for row in rows:
        found = latest_price(row)
        if found is None:  # keep the last known price so the page still works
            failed.append(row["ticker"])
            found = old_prices.get(row["ticker"])
        if found is None:
            sys.exit(f"No price at all for {row['ticker']}: nothing written")
        prices[row["ticker"]] = found
    new = build(rows, prices)
    if new != old:
        OUTPUT.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {OUTPUT.name}: value {new['value']:,}, P&L {new['pnl']:+,}")
    else:
        print("No change")
    for p in new["positions"]:
        print(f"  {p['ticker']:8} {p['view']:5} {p['entry_price']:>9} -> {p['price']:>9}  {p['return_pct']:+.1f}%  {p['pnl']:+,}  ({p['price_time']})")
    if failed:
        sys.exit(f"Price lookup failed for: {', '.join(failed)} (last known price kept)")


if __name__ == "__main__":
    main()
