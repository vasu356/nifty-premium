"""Build Sensex datasets:
  data/sensex_options_all.csv.gz  (from data/bse_fo_daily/, same columns as the Nifty file plus underlying, lot, last)
  data/sensex_index.csv           (daily OHLC of S&P BSE SENSEX from Yahoo ^BSESN, cross-checked with bhavcopy underlying)
Prints coverage diagnostics (rows per day, strike range around spot for the nearest expiry, expiry weekdays)."""
import os, glob, json, urllib.request, datetime as dt, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
fs = sorted(glob.glob(os.path.join(ROOT, "data", "bse_fo_daily", "*.csv.gz")))
O = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
O = O.dropna(subset=["strike", "opt", "close"]); O = O[O.close >= 0]
O.loc[O.date < "2024-06-01", "underlying"] = np.nan   # old-format column is the option's weighted average price, not the index
O = O.sort_values(["date", "expiry", "opt", "strike"]).drop_duplicates(["date", "expiry", "opt", "strike"], keep="last")
O.to_csv(os.path.join(ROOT, "data", "sensex_options_all.csv.gz"), index=False, compression="gzip", float_format="%.4g")
print(f"options: {len(O):,} rows, {O.date.nunique()} days, {O.expiry.nunique()} expiries, {O.date.min()} .. {O.date.max()}")
# index
u = "https://query1.finance.yahoo.com/v8/finance/chart/%5EBSESN?interval=1d&period1=1577836800&period2=" + str(int(dt.datetime.now().timestamp()))
r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]
q = r["indicators"]["quote"][0]
I = pd.DataFrame({"date": [dt.datetime.fromtimestamp(t, IST).date().isoformat() for t in r["timestamp"]], "open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"]}).dropna()
I = I.drop_duplicates("date", keep="last")
und = O.groupby("date").underlying.median()
chk = I.set_index("date").close.to_frame().join(und, how="inner"); chk["diff"] = chk.close - chk.underlying
print("Yahoo close vs bhavcopy underlying: days", len(chk), "| median |diff|", round(chk["diff"].abs().median(), 2), "| 95% |diff|", round(chk["diff"].abs().quantile(.95), 2))
# fill option days missing in Yahoo with bhavcopy underlying (close only)
miss = sorted(set(O.date) - set(I.date))
if miss:
    nif = pd.read_csv(os.path.join(ROOT, "data", "nifty_index.csv")).set_index("date").close
    adds = []
    for d in miss:
        if d in und and und[d] == und[d]:
            v = und[d]; how = "bhavcopy underlying"
        else:
            prev = I[I.date < d].iloc[-1]; npv = nif[nif.index < d].iloc[-1]
            v = prev.close * nif.get(d, npv) / npv; how = "scaled by Nifty move"
        adds.append(dict(date=d, open=v, high=v, low=v, close=v)); print("filled", d, round(v, 2), how)
    I = pd.concat([I, pd.DataFrame(adds)]).sort_values("date")
I.to_csv(os.path.join(ROOT, "data", "sensex_index.csv"), index=False, float_format="%.2f")
print(f"index: {len(I)} days {I.date.min()} .. {I.date.max()}")
# diagnostics
O["wd"] = pd.to_datetime(O.expiry).dt.day_name().str[:3]
ex = O[["expiry", "wd"]].drop_duplicates(); ex["q"] = ex.expiry.str[:7]
print("expiry weekdays by quarter:"); print(ex.groupby(["q", "wd"]).size().unstack(fill_value=0).to_string())
spot = I.set_index("date").close
rows = []
for d, g in O.groupby("date"):
    e = min([x for x in g.expiry.unique() if x >= d], default=None)
    if e is None or d not in spot: continue
    s = spot[d]; h = g[(g.expiry == e) & (g.contracts > 0)]
    ce, pe = h[h.opt == "CE"].strike, h[h.opt == "PE"].strike
    rows.append(dict(date=d, n=len(g), traded_near=len(h), ce_max_pct=(ce.max() / s - 1) * 100 if len(ce) else np.nan, pe_min_pct=(1 - pe.min() / s) * 100 if len(pe) else np.nan))
C = pd.DataFrame(rows); C["q"] = C.date.str[:7]
print("coverage of the nearest expiry (traded strikes), quarterly medians:")
print(C.groupby(C.date.str[:4] + "Q" + ((pd.to_datetime(C.date).dt.month - 1) // 3 + 1).astype(str))[["n", "traded_near", "ce_max_pct", "pe_min_pct"]].median().round(2).to_string())
