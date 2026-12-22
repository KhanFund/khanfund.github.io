#!/usr/bin/env python3
"""Rebuild data/portfolio.json from data/positions.csv and the latest share prices.

How it works
  1. data/positions.csv is the only file edited by hand: one row per position.
  2. This script looks up the latest price and the dividends since entry for
     each row (Yahoo Finance), does the same for the S&P 500 and the FTSE 100,
     works out every figure, and writes data/portfolio.json.
  3. portfolio.html reads data/portfolio.json and draws the page.

Rules
  - Return is the share price change plus dividends, in the share's own
    currency. Dividends count in full from the ex-dividend date and are not
    reinvested. No costs or currency moves.
  - A short makes money when the price falls and pays any dividends:
    (entry - price - dividends) / entry.
  - Profit or loss = capital x return, in the portfolio currency.
  - Return on invested capital = total profit or loss / capital in positions.
  - Each position is compared with the S&P 500 and the FTSE 100 over the same
    dates (entry date to now). Index returns include dividends. The total row
    weights each position's comparison by the capital in it.
  - "This year" figures run from the last close of the previous year.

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
# Each index is tracked through a series that includes dividends. The first symbol that works is used.
BENCHMARKS = [
    ("sp500", "S&P 500", ["^SP500TR", "SPY"]),      # total return index, then the SPDR fund
    ("ftse100", "FTSE 100", ["CUKX.L", "ISF.L"]),   # iShares FTSE 100 funds (accumulating, then distributing)
]
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
UTC = dt.timezone.utc


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def quote(price, when, currency, closes, dividends, entry_date):
    """Turn raw price history into the figures needed for one position.
    closes is a list of (date, low, high, close) and dividends a list of (date, amount), from the entry date onwards."""
    when = when.astimezone(UTC)
    year_start = dt.date(when.year, 1, 1)
    since_entry = sum(amount for day, amount in dividends if day > entry_date)
    if entry_date < year_start:  # held over the year end: this year starts from last year's final close
        earlier = [bar[3] for bar in closes if bar[0] < year_start]
        year_base = earlier[-1] if earlier else None
        year_dividends = sum(amount for day, amount in dividends if day >= year_start)
    else:
        year_base, year_dividends = None, since_entry
    entry_day = next(((bar[1], bar[2], bar[3]) for bar in closes if bar[0] == entry_date), None)
    found = {"price": price, "when": when, "currency": currency, "dividends": since_entry,
             "year_base": year_base, "year_dividends": year_dividends, "entry_day": entry_day}
    if currency == "GBp":  # London shares are quoted in pence
        for key in ("price", "dividends", "year_base", "year_dividends"):
            found[key] = None if found[key] is None else found[key] / 100
        found["currency"] = "GBP"
    return found


def yahoo_library(symbol, entry_date):
    """Yahoo Finance through the yfinance library."""
    import yfinance
    ticker = yfinance.Ticker(symbol)
    history = ticker.history(start=entry_date.isoformat(), interval="1d", auto_adjust=False, actions=True)
    if history.empty:
        raise ValueError("no price history returned")
    meta = ticker.get_history_metadata()
    when = meta["regularMarketTime"]
    when = when.to_pydatetime() if hasattr(when, "to_pydatetime") else dt.datetime.fromtimestamp(int(when), UTC)
    closes = [(day.date(), float(row["Low"]), float(row["High"]), float(row["Close"]))
              for day, row in history.iterrows() if row["Close"] == row["Close"]]
    dividends = [(day.date(), float(amount)) for day, amount in history["Dividends"].items() if amount > 0]
    found = quote(float(meta["regularMarketPrice"]), when, meta["currency"], closes, dividends, entry_date)
    return found


def yahoo_direct(symbol, entry_date):
    """Backup: the same Yahoo Finance data without the library."""
    start = int(dt.datetime.combine(entry_date, dt.time(), UTC).timestamp())
    end = int(dt.datetime.now(UTC).timestamp()) + 86400
    last_error = None
    for host in ("query1", "query2"):
        try:
            data = json.loads(fetch(f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}"
                                    f"?period1={start}&period2={end}&interval=1d&events=div"))
            result = data["chart"]["result"][0]
            meta, offset = result["meta"], int(result["meta"].get("gmtoffset", 0))
            local_day = lambda stamp: dt.datetime.fromtimestamp(int(stamp) + offset, UTC).date()
            bars = result["indicators"]["quote"][0]
            closes = [(local_day(stamp), low, high, close) for stamp, low, high, close
                      in zip(result.get("timestamp", []), bars["low"], bars["high"], bars["close"]) if close is not None]
            dividends = [(local_day(event["date"]), float(event["amount"]))
                         for event in result.get("events", {}).get("dividends", {}).values()]
            when = dt.datetime.fromtimestamp(int(meta["regularMarketTime"]), UTC)
            return quote(float(meta["regularMarketPrice"]), when, meta["currency"], closes, dividends, entry_date)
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


def index_series(symbols, start):
    """Daily closes including dividends for an index, as a list of (date, value). None if every symbol fails."""
    for symbol in symbols:
        try:
            import yfinance
            history = yfinance.Ticker(symbol).history(start=start.isoformat(), interval="1d", auto_adjust=True)
            series = [(day.date(), float(close)) for day, close in history["Close"].items() if close == close and close > 0]
            if len(series) < 2:
                raise ValueError("no price history returned")
            return symbol, series
        except Exception as error:
            print(f"WARNING index {symbol} failed: {error}", file=sys.stderr)
    return None


def change_since(series, day):
    """Percentage change in an index from its last close on or before `day` to its latest close."""
    earlier = [value for date, value in series if date <= day]
    base = earlier[-1] if earlier else series[0][1]
    return (series[-1][1] / base - 1) * 100


def build(rows, prices, indices):
    """Work out every figure the page shows.
    prices maps ticker -> latest figures; indices maps benchmark key -> (symbol, series) or is empty."""
    year = max(found["when"] for found in prices.values()).year
    year_start = dt.date(year, 1, 1)
    positions, year_known = [], True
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
        if entry_date >= year_start:
            year_ret = ret
        elif found.get("year_base") is not None:  # gain since last year's final close, on the original capital
            year_ret = direction * (price + found["year_dividends"] - found["year_base"]) / entry_price
        else:
            year_ret, year_known = None, False
        position = {
            "name": row["name"], "ticker": row["ticker"], "view": view,
            "entry_date": entry_date.isoformat(), "entry_price": entry_price, "currency": row["currency"],
            "price": round(price, 4), "price_time": when.strftime("%Y-%m-%dT%H:%MZ"),
            "days_held": (when.date() - entry_date).days,
            "dividends": round(dividends, 4),
            "return_pct": round(ret * 100, 1),
            "capital": round(capital), "weight_pct": round(capital / START_CAPITAL * 100, 1),
            "pnl": round(capital * ret),
            "year_base": None if found.get("year_base") is None else round(found["year_base"], 4),
            "year_dividends": None if found.get("year_dividends") is None else round(found["year_dividends"], 4),
            "year_pnl": None if year_ret is None else round(capital * year_ret),
            "versus": {},
            "intro": row.get("intro", "").strip(), "writeup": row.get("writeup", "").strip(),
        }
        for key, (symbol, series) in indices.items():  # the index over the same dates as the position
            index_pct = round(change_since(series, entry_date), 1)
            position["versus"][key] = {"index_pct": index_pct, "difference_pts": round(position["return_pct"] - index_pct, 1)}
        positions.append(position)
    pnl = sum(p["pnl"] for p in positions)
    long_capital = sum(p["capital"] for p in positions if p["view"] == "Long")
    short_capital = sum(p["capital"] for p in positions if p["view"] == "Short")
    invested = long_capital + short_capital
    benchmarks = [{"key": key, "name": name, "symbol": indices[key][0],
                   "year_pct": round(change_since(indices[key][1], year_start - dt.timedelta(days=1)), 1)}
                  for key, name, _ in BENCHMARKS if key in indices]
    year_pnl = sum(p["year_pnl"] for p in positions) if year_known else None
    invested_return_pct = round(pnl / invested * 100, 1) if invested else 0.0
    total_versus = {}  # the index over each position's own dates, weighted by the capital in each position
    for key in indices:
        index_pct = round(sum(p["capital"] * p["versus"][key]["index_pct"] for p in positions) / invested, 1) if invested else 0.0
        total_versus[key] = {"index_pct": index_pct, "difference_pts": round(invested_return_pct - index_pct, 1)}
    return {
        "currency": PORTFOLIO_CURRENCY, "start_capital": START_CAPITAL,
        "updated": max(p["price_time"] for p in positions),
        "value": START_CAPITAL + pnl, "pnl": pnl, "pnl_pct": round(pnl / START_CAPITAL * 100, 1),
        "invested": invested,
        "invested_return_pct": invested_return_pct,
        "total_versus": total_versus,
        "longs": sum(p["view"] == "Long" for p in positions), "shorts": sum(p["view"] == "Short" for p in positions),
        "ahead": sum(p["pnl"] > 0 for p in positions),
        "gross_pct": round(invested / START_CAPITAL * 100, 1),
        "net_pct": round((long_capital - short_capital) / START_CAPITAL * 100, 1),
        "cash_pct": round((START_CAPITAL - invested) / START_CAPITAL * 100, 1),
        "year": year,
        "year_pnl": year_pnl,
        "year_return_pct": round(year_pnl / invested * 100, 1) if year_pnl is not None and invested else None,
        "benchmarks": benchmarks,
        "benchmark_year_average_pct": round(sum(b["year_pct"] for b in benchmarks) / len(benchmarks), 1) if benchmarks else None,
        "positions": positions,
    }


def main():
    with open(POSITIONS, newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("ticker", "").strip()]
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {"positions": []}
    stamp = lambda text: dt.datetime.strptime(text, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)
    last_known = {p["ticker"]: {"price": p["price"], "when": stamp(p["price_time"]), "dividends": p.get("dividends", 0.0),
                                "year_base": p.get("year_base"), "year_dividends": p.get("year_dividends")}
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

    year = max(found["when"] for found in prices.values()).year
    earliest = min([dt.date.fromisoformat(row["entry_date"]) for row in rows] + [dt.date(year - 1, 12, 20)])
    indices = {}
    for key, name, symbols in BENCHMARKS:
        result = index_series(symbols, earliest - dt.timedelta(days=7))
        if result:
            indices[key] = result
        else:
            failed.append(name)

    new = build(rows, prices, indices)
    if len(indices) < len(BENCHMARKS) and old.get("benchmarks"):  # an index lookup failed: keep the last comparison shown
        new["benchmarks"], new["benchmark_year_average_pct"] = old["benchmarks"], old.get("benchmark_year_average_pct")
        new["total_versus"] = old.get("total_versus", {})
        old_versus = {p["ticker"]: p.get("versus", {}) for p in old["positions"]}
        for position in new["positions"]:
            position["versus"] = old_versus.get(position["ticker"], {})
    if new != old:
        OUTPUT.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {OUTPUT.name}: value {new['value']:,}, P&L {new['pnl']:+,}, on invested capital {new['invested_return_pct']:+.1f}%")
    else:
        print("No change")
    for p in new["positions"]:
        versus = "  ".join(f"{key} {v['index_pct']:+.1f}% ({v['difference_pts']:+.1f} pts)" for key, v in p["versus"].items())
        print(f"  {p['ticker']:8} {p['view']:5} {p['entry_price']:>9} -> {p['price']:>9}  div {p['dividends']:.2f}  "
              f"{p['return_pct']:+.1f}%  {p['pnl']:+,}  ({p['price_time']})  {versus}")
    print(f"  {new['year']}: mine {new['year_return_pct']}%  " + "  ".join(f"{b['name']} {b['year_pct']:+.1f}% [{b['symbol']}]" for b in new["benchmarks"])
          + f"  average {new['benchmark_year_average_pct']}%")
    if failed:
        sys.exit(f"Lookup failed for: {', '.join(failed)} (last known figures kept)")


if __name__ == "__main__":
    main()
