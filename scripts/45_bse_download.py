"""Download BSE equity-derivatives bhavcopies and keep SENSEX index-option rows.

Formats:
  new (UDiFF, mid-2024 onward): https://www.bseindia.com/download/BhavCopy/Derivative/BhavCopy_BSE_FO_0_0_0_YYYYMMDD_F_0000.CSV
  old (zip, before):            https://www.bseindia.com/download/Bhavcopy/Derivative/bhavcopyDD-MM-YY.zip
BSE lists only contracts with trades or open interest, so far strikes can be missing on quiet days.
Writes data/bse_fo_daily/YYYYMMDD.csv.gz with unified columns:
  date, expiry, strike, opt, open, high, low, close, settle, last, contracts, oi, underlying, lot
Usage: python3 -I scripts/45_bse_download.py [START] [END]   (default 2023-05-12 .. today); existing days are skipped."""
import os, sys, io, zipfile, time, datetime as dt, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "bse_fo_daily"); os.makedirs(OUT, exist_ok=True)
HDR = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bseindia.com/"}
COLS = ["date", "expiry", "strike", "opt", "open", "high", "low", "close", "settle", "last", "contracts", "oi", "underlying", "lot"]


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=40) as r:
                b = r.read(); ct = r.headers.get("Content-Type", "")
                if "html" in ct.lower() or b[:15].lower().startswith(b"<!doctype") or b[:5].lower() == b"<html":
                    return None
                return b
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception:
            pass
        time.sleep(1.5 * (k + 1))
    return None


def parse_new(b, day):
    d = pd.read_csv(io.BytesIO(b))
    s = d[(d.TckrSymb == "SENSEX") & (d.FinInstrmTp == "IDO")]
    if s.empty: return None
    return pd.DataFrame({"date": day, "expiry": pd.to_datetime(s.XpryDt).dt.strftime("%Y-%m-%d"), "strike": s.StrkPric.astype(float), "opt": s.OptnTp,
                         "open": s.OpnPric, "high": s.HghPric, "low": s.LwPric, "close": s.ClsPric, "settle": s.SttlmPric, "last": s.LastPric,
                         "contracts": s.TtlTradgVol, "oi": s.OpnIntrst, "underlying": s.UndrlygPric, "lot": s.NewBrdLotQty})


def parse_old(b, day):
    z = zipfile.ZipFile(io.BytesIO(b)); d = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
    d.columns = [c.strip() for c in d.columns]
    s = d[(d["Contract Type"].astype(str).str.strip() == "IO") & d.Symbol.astype(str).str.startswith("SENSEX")]
    if s.empty: return None
    num = lambda c: pd.to_numeric(s[c].astype(str).str.strip().replace("-", None), errors="coerce")
    return pd.DataFrame({"date": day, "expiry": pd.to_datetime(s.Expiry.str.strip(), format="%d %b %Y").dt.strftime("%Y-%m-%d"), "strike": num("Strike"),
                         "opt": s["Option Type"].str.strip().map({"CALL": "CE", "PUT": "PE"}), "open": num("Open"), "high": num("High"), "low": num("Low"),
                         "close": num("Close"), "settle": float("nan"), "last": num("Close"), "contracts": num("Contracts Traded"), "oi": num("Open Interest"),
                         "underlying": num("Wt. Avg. Price"), "lot": float("nan")})


def one(day):
    ds = day.strftime("%Y%m%d"); path = os.path.join(OUT, ds + ".csv.gz")
    if os.path.exists(path): return ds, "have"
    df = None
    if day >= dt.date(2024, 6, 1):
        b = get(f"https://www.bseindia.com/download/BhavCopy/Derivative/BhavCopy_BSE_FO_0_0_0_{ds}_F_0000.CSV")
        if b: df = parse_new(b, day.isoformat())
    if df is None:
        b = get(f"https://www.bseindia.com/download/Bhavcopy/Derivative/bhavcopy{day.strftime('%d-%m-%y')}.zip")
        if b:
            try: df = parse_old(b, day.isoformat())
            except Exception: df = None
    if df is None: return ds, "none"
    df[COLS].to_csv(path, index=False, compression="gzip"); return ds, "ok"


def main():
    a = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date(2023, 5, 12)
    z = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date.today()
    days = [a + dt.timedelta(i) for i in range((z - a).days + 1)]
    days = [d for d in days if d.weekday() < 5 or d in (dt.date(2024, 1, 20), dt.date(2024, 3, 2), dt.date(2024, 5, 18), dt.date(2025, 2, 1), dt.date(2026, 2, 1), dt.date(2026, 11, 8))]
    res = {}
    with ThreadPoolExecutor(4) as ex:
        for ds, st in ex.map(one, days):
            res[st] = res.get(st, 0) + 1
    print(res)


if __name__ == "__main__":
    main()
