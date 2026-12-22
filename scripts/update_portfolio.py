#!/usr/bin/env python3
"""Rebuild data/portfolio.json from data/positions.csv and the latest share prices.

How it works
  1. data/positions.csv is the only file edited by hand: one row per position.
  2. This script looks up the latest price and the dividends since entry for
     each row (Yahoo Finance), works out return and profit or loss, and writes
     data/portfolio.json.
  3. portfolio.html reads data/portfolio.json and draws the page.

Rules
  - Return is the share price change plus dividends, in the share's own
    currency. Dividends count in full from the ex-dividend date and are not
    reinvested. No costs or currency moves.
  - A short makes money when the price falls and pays any dividends:
    (entry - price - dividends) / entry.
  - Profit or loss = capital x return, in the portfolio currency.

Run by .github/workflows/update-portfolio.yml. To run by hand: python3 scripts/update_portfolio.py
Needs the yfinance library (pip install yfinance).
"""
import csv
import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path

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


def quote(price, when, currency, dividends, entry_day):
    if currency == "GBp":  # London shares are quoted in pence
        price, dividends, currency = price / 100, dividends / 100, "GBP"
    return {"price": price, "when": when.astimezone(dt.timezone.utc), "currency": currency,
            "dividends": dividends, "entry_day": entry_day}


def yahoo_library(symbol, entry_date):
    """Yahoo Finance through the yfinance library: latest price, plus dividends since entry."""
    import yfinance
    ticker = yfinance.Ticker(symbol)
    history = ticker.history(start=entry_date.isoformat(), interval="1d", auto_adjust=False, actions=True)
    if history.empty:
        raise ValueError("no price history returned")
    meta = ticker.get_history_metadata()
    when = meta["regularMarketTime"]
    when = when.to_pydatetime() if hasattr(when, "to_pydatetime") else dt.datetime.fromtimestamp(int(when), dt.timezone.utc)
    dividends = sum(float(amount) for day, amount in history["Dividends"].items() if amount > 0 and day.date() > entry_date)
    first = history.iloc[0]
    entry_day = (float(first["Low"]), float(first["High"]), float(first["Close"])) if history.index[0].date() == entry_date else None
    return quote(float(meta["regularMarketPrice"]), when, meta["currency"], dividends, entry_day)


def yahoo_direct(symbol, entry_date):
    """Backup: the same Yahoo Finance data without the library."""
    start = int(dt.datetime.combine(entry_date, dt.time(), dt.timezone.utc).timestamp())
    end = int(dt.datetime.now(dt.timezone.utc).timestamp()) + 86400
    last_error = None
    for host in ("query1", "query2"):
        try:
            data = json.loads(fetch(f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}"
                                    f"?period1={start}&period2={end}&interval=1d&events=div"))
            result = data["chart"]["result"][0]
            meta, offset = result["meta"], int(result["meta"].get("gmtoffset", 0))
            local_day = lambda stamp: dt.datetime.fromtimestamp(int(stamp) + offset, dt.timezone.utc).date()
            events = result.get("events", {}).get("dividends", {}).values()
            dividends = sum(float(event["amount"]) for event in events if local_day(event["date"]) > entry_date)
            when = dt.datetime.fromtimestamp(int(meta["regularMarketTime"]), dt.timezone.utc)
            return quote(float(meta["regularMarketPrice"]), when, meta["currency"], dividends, None)
        except Exception as error:  # try the second host before giving up
            last_error = error
    raise last_error


def latest(row):
    """Latest price and dividends for one position, or None if every source fails."""
    entry_date = dt.date.fromisoformat(row["entry_date"])
    for source in (yahoo_library, yahoo_direct):
        try:
            found = source(row["yahoo_symbol"], entry_date)
            if found["currency"] != row["currency"]:
                raise ValueError(f"price is in {found['currency']}, positions.csv says {row['currency']}")
            if not found["price"] > 0:
                raise ValueError(f"bad price {found['price']}")
            if found["entry_day"]:  # shown in the job log so the entry price can be checked
                low, high, close = found["entry_day"]
                inside = "inside" if low <= float(row["entry_price"]) <= high else "OUTSIDE"
                print(f"  {row['ticker']}: entry {row['entry_price']} is {inside} the range on {entry_date} "
                      f"(low {low:.2f}, high {high:.2f}, close {close:.2f})")
            return found
        except Exception as error:
            print(f"WARNING {row['ticker']}: {source.__name__} failed: {error}", file=sys.stderr)
    return None


def build(rows, prices):
    """Work out every figure the page shows. prices maps ticker -> latest price, time and dividends."""
    positions = []
    for row in rows:
        found = prices[row["ticker"]]
        price, when, dividends = found["price"], found["when"], found["dividends"]
        entry_price, capital = float(row["entry_price"]), float(row["capital"])
        entry_date = dt.date.fromisoformat(row["entry_date"])
        view = row["view"].strip().capitalize()
        if view not in ("Long", "Short"):
            raise ValueError(f"{row['ticker']}: view must be Long or Short")
        direction = 1 if view == "Long" else -1
        ret = direction * (price + dividends - entry_price) / entry_price  # a short pays the dividends
        positions.append({
            "name": row["name"], "ticker": row["ticker"], "view": view,
            "entry_date": entry_date.isoformat(), "entry_price": entry_price, "currency": row["currency"],
            "price": round(price, 4), "price_time": when.strftime("%Y-%m-%dT%H:%MZ"),
            "days_held": (when.date() - entry_date).days,
            "dividends": round(dividends, 4),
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
    stamp = lambda text: dt.datetime.strptime(text, "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc)
    last_known = {p["ticker"]: {"price": p["price"], "when": stamp(p["price_time"]), "dividends": p.get("dividends", 0.0)}
                  for p in old["positions"]}
    prices, failed = {}, []
    for row in rows:
        found = latest(row)
        if found is None:  # keep the last known figures so the page still works
            failed.append(row["ticker"])
            found = last_known.get(row["ticker"])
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
        print(f"  {p['ticker']:8} {p['view']:5} {p['entry_price']:>9} -> {p['price']:>9}  div {p['dividends']:.2f}  {p['return_pct']:+.1f}%  {p['pnl']:+,}  ({p['price_time']})")
    if failed:
        sys.exit(f"Price lookup failed for: {', '.join(failed)} (last known price kept)")


if __name__ == "__main__":
    main()
