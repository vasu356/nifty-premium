"""Sensex weekly-option selling research (BSE data, 15 May 2023 -> latest).

Realistic inputs:
  * Sensex reading = Sensex close x (Nifty live minute / Nifty close)  [proxy validated: ~75 pt error vs ~108 for the close]
    live minute = 15:14 before 7 Dec 2026, 15:29 from 7 Dec 2026
  * centre = reading + sh * (reading - Sensex close 5 trading days ago)
  * S = ATM straddle (BSE closing prices) of the nearest expiry; trade prices = BSE closing prices;
    expiry legs settle at intrinsic on the Sensex close of the last trading day <= expiry.
  * charges = Rs 65 per leg per lot = 3.25 points per leg at lot 20 (lot 25 from Jan 2027 contracts -> 2.6 points)
Eras by Sensex expiry weekday: FRI (2023-05-15..2024-12-31), TUE (2025-01-01..2025-08-31), THU (2025-09-01 ->).
Outputs (results/sensex/):
  decay_map.csv      leg-level: dte x side x distance x exit (next close / expiry), per era
  strangles.csv.gz   every trade of every strangle / far-option variant
"""
import os, sys, importlib, itertools, math, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
labm = importlib.import_module("08_strategy_lab")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, "results", "sensex"); os.makedirs(OUT, exist_ok=True)
CH = 65.0 / 20.0
L = labm.Lab(start="2023-05-01", opt_file="sensex_options_all.csv.gz", idx_file="sensex_index.csv")
NI = pd.read_csv(os.path.join(ROOT, "data", "nifty_index.csv")).set_index("date").close
m14 = pd.read_csv(os.path.join(ROOT, "data", "market", "nifty_1min_combined.csv")); m14 = m14[m14.datetime.str[11:16] == "15:14"]
LIVE_N = dict(zip(m14.datetime.str[:10], m14.close))
y = pd.read_csv(os.path.join(ROOT, "data", "market", "nifty_1m.csv")); y = y[(y.ts >= "2026-12-07") & (y.ts.str[11:16] == "15:29")]
LIVE_N.update(dict(zip(y.ts.str[:10], y.close)))
vix = pd.read_csv(os.path.join(ROOT, "data", "market", "vix_1d.csv")); vix["d"] = vix.ts.str[:10]; vix = vix.set_index("d").close; VREL = vix / vix.rolling(20).mean()
def era(d): return "FRI" if d <= "2024-12-31" else ("TUE" if d <= "2025-08-31" else "THU")
SETTLE = {}
def settle_day(e):
    if e not in SETTLE: SETTLE[e] = max(x for x in L.days if x <= e)
    return SETTLE[e]
def value(x, e, o, k):
    if x == settle_day(e) and e <= L.days[-1]:
        s = L.spot[x]; return max(0.0, s - k) if o == "CE" else max(0.0, k - s)
    q = L.q(x, e, o, k)
    if q is None: return None
    return q["close"]
def pick(d, e, o, tgt):
    c = L.chain.get((d, e, o))
    if c is None: return None
    ok = (c["contracts"] > 0) & (c["close"] > 0)
    if not ok.any(): return None
    idx = np.where(ok)[0]; K = c["strike"][idx]
    j = idx[np.argmin(np.abs(K - tgt) + 1e-3 * ((K < tgt) if o == "CE" else (K > tgt)))]
    k = c["strike"][j]
    if abs(k - tgt) > 0.004 * tgt: return None          # nearest traded strike too far from target: data gap
    return k, c["close"][j]

ctx = []
for i, d in enumerate(L.days[:-1]):
    if d < "2023-05-15" or d not in NI or d not in LIVE_N: continue
    e = L.expiry(d)
    if e is None: continue
    n = L.dte(d, e)
    if n < 1 or n > 6: continue
    at = L.atm(d, e)
    if at is None: continue
    sc = L.spot[d]; rd = sc * LIVE_N[d] / NI[d]
    j = L.allidx.index(d); ref5 = L.idx.close.iloc[j - 5]
    ctx.append(dict(i=i, d=d, e=e, n=n, S=at[1] + at[2], rd=rd, ch5=rd - ref5, x=L.days[i + 1], era=era(d), vrel=VREL.get(d, np.nan), vix=vix.get(d, np.nan)))
print(len(ctx), "entry days;", pd.Series([c["era"] for c in ctx]).value_counts().to_dict())

# ---------- leg-level decay map
M = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0]
rows = []
for c in ctx:
    for o, m in itertools.product(("CE", "PE"), M):
        r = pick(c["d"], c["e"], o, c["rd"] + m * c["S"] if o == "CE" else c["rd"] - m * c["S"])
        if r is None: continue
        k, px = r
        v1 = value(c["x"], c["e"], o, k)
        sd = settle_day(c["e"]); ve = value(sd, c["e"], o, k) if c["e"] <= L.days[-1] else None
        rows.append(dict(d=c["d"], era=c["era"], dte=c["n"], side=o, m=m, credit=px, next=None if v1 is None else px - v1 - CH, expiry=None if ve is None else px - ve - CH))
D = pd.DataFrame(rows); D.to_csv(os.path.join(OUT, "decay_map_legs.csv.gz"), index=False, float_format="%.3f")

# ---------- strategy variants (all trades)
T = []
def add(fam, var, c, net, credit):
    if net is not None: T.append(dict(fam=fam, var=var, d=c["d"], e=c["e"], dte=c["n"], era=c["era"], net=net, credit=credit, vrel=c["vrel"]))
def strangle(c, kc, kp, sh, exit_="next", wing=None):
    cen = c["rd"] + sh * c["ch5"]
    ce = pick(c["d"], c["e"], "CE", max(cen + kc * c["S"], c["rd"])); pe = pick(c["d"], c["e"], "PE", min(cen - kp * c["S"], c["rd"]))
    if ce is None or pe is None: return None, None
    x = c["x"] if exit_ == "next" else settle_day(c["e"])
    if exit_ == "expiry" and c["e"] > L.days[-1]: return None, None
    a, b = value(x, c["e"], "CE", ce[0]), value(x, c["e"], "PE", pe[0])
    if a is None or b is None: return None, None
    return ce[1] + pe[1] - a - b - 2 * CH, ce[1] + pe[1]
def single(c, o, m, exit_="expiry"):
    k = pick(c["d"], c["e"], o, c["rd"] + m * c["S"] if o == "CE" else c["rd"] - m * c["S"])
    if k is None or c["e"] > L.days[-1]: return None, None
    v = value(settle_day(c["e"]), c["e"], o, k[0])
    return (None, None) if v is None else (k[1] - v - CH, k[1])
KC = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0); KP = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
for c in ctx:
    if c["n"] in (1, 2):
        for kc, kp, sh in itertools.product(KC, KP, (0.0, 0.15)):
            net, cr = strangle(c, kc, kp, sh); add(f"strangle dte{c['n']}", f"call {kc} / put {kp} / shift {sh}", c, net, cr)
    if c["n"] in (2, 3, 4):
        for kc, kp in ((0.75, 1.0), (1.0, 1.0), (1.0, 1.25), (1.25, 1.5), (1.5, 1.5)):
            net, cr = strangle(c, kc, kp, 0.15, exit_="expiry"); add(f"hold-to-expiry strangle dte{c['n']}", f"call {kc} / put {kp}", c, net, cr)
    if c["n"] in (2, 3, 4, 5):
        for m in (1.5, 2.0, 2.5, 3.0):
            net, cr = single(c, "PE", m); add(f"far put dte{c['n']}", f"put {m}xS", c, net, cr)
        for m in (2.0, 2.5, 3.0):
            net, cr = single(c, "CE", m); add(f"far call dte{c['n']}", f"call {m}xS", c, net, cr)
T = pd.DataFrame(T); T.to_csv(os.path.join(OUT, "strategy_trades.csv.gz"), index=False, float_format="%.3f")
print(len(D), "leg rows;", len(T), "strategy trades")
