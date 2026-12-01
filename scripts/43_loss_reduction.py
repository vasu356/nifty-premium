"""Loss-reduction study for the Fri (dte 2, overnight) and Mon (dte 1, into expiry) strangles.

Realistic inputs: live 15:14 Nifty; centre = Nifty + 0.15*(Nifty - official close 5 trading days ago); S = ATM straddle (NSE close);
trade prices = NSE closing prices; expiry legs settle at intrinsic on the official close; 1 point charge per leg.
Variants: S-multiple grid, delta-based strikes (Black-76 IV per strike, forward from put-call parity), VIX / move / richness
filters, Monday wings. Eras: P1 2021-Aug 2025, P2a Sep 2025-Jul 2026, P2b 3 Aug 2026 onward.
Writes results/manual/loss_reduction_trades.csv.gz and prints summaries."""
import os, sys, importlib, math, itertools, numpy as np, pandas as pd
from scipy.stats import norm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
labm = importlib.import_module("08_strategy_lab")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, "results", "manual")
pd.set_option("display.width", 280); pd.set_option("display.max_rows", 300)
L = labm.Lab(start="2020-11-15")
m1 = pd.read_csv(os.path.join(ROOT, "data", "market", "nifty_1min_combined.csv")); m1 = m1[m1.datetime.str[11:16] == "15:14"]
LIVE = dict(zip(m1.datetime.str[:10], m1.close))
vix = pd.read_csv(os.path.join(ROOT, "data", "market", "vix_1d.csv")); vix["d"] = vix.ts.str[:10]; vix = vix.set_index("d").close
VIX20 = vix.rolling(20).mean()
def settle_day(e): return max(x for x in L.days if x <= e)

def implied_vol(price, F, K, T, is_call):
    price = np.asarray(price, float); K = np.asarray(K, float)
    lo, hi = np.full(price.shape, 1e-4), np.full(price.shape, 5.0)
    for _ in range(60):
        mid = (lo + hi) / 2; sd = mid * math.sqrt(T)
        d1 = (np.log(F / K) + 0.5 * sd ** 2) / sd; d2 = d1 - sd
        val = F * norm.cdf(d1) - K * norm.cdf(d2) if is_call else K * norm.cdf(-d2) - F * norm.cdf(-d1)
        hi = np.where(val > price, mid, hi); lo = np.where(val > price, lo, mid)
    return (lo + hi) / 2

def deltas(F, K, iv, T, is_call):
    sd = iv * math.sqrt(T); d1 = (np.log(F / K) + 0.5 * sd ** 2) / sd
    return norm.cdf(d1) if is_call else norm.cdf(d1) - 1

# ---------- per-day context
days = []
for i, d in enumerate(L.days[:-1]):
    if d < "2021-01-04" or d not in LIVE: continue
    e = L.expiry(d)
    if e is None or settle_day(e) <= d: continue
    n = L.dte(d, e)
    if n not in (1, 2): continue
    if n == 1 and e > L.days[-1]: continue   # expiry not in the data yet
    at = L.atm(d, e)
    if at is None: continue
    sp = LIVE[d]; S = at[1] + at[2]; j = L.allidx.index(d)
    c = sp + 0.15 * (sp - L.idx.close.iloc[j - 5])
    x = L.days[i + 1]; F = at[0] + at[1] - at[2]
    T = max((pd.Timestamp(settle_day(e)) - pd.Timestamp(d)).days, 0.25) / 365.0
    ch = {o: L.chain[(d, e, o)] for o in ("CE", "PE")}
    ok = {o: (ch[o]["contracts"] > 0) & (ch[o]["close"] > 0) for o in ch}
    dl = {}
    for o in ("CE", "PE"):
        K = ch[o]["strike"]; P = ch[o]["close"]; otm = (K > F) if o == "CE" else (K < F)
        m = ok[o] & otm
        iv = np.full(K.shape, np.nan); dd = np.full(K.shape, np.nan)
        if m.any():
            iv[m] = implied_vol(P[m], F, K[m], T, o == "CE"); dd[m] = deltas(F, K[m], iv[m], T, o == "CE")
        dl[o] = dd
    v = vix.get(d, np.nan); v20 = VIX20.get(d, np.nan); vprev = vix.shift(1).get(d, np.nan)
    days.append(dict(i=i, d=d, e=e, x=x, n=n, sp=sp, S=S, c=c, F=F, ch=ch, ok=ok, dl=dl, settle=(x == settle_day(e) and e <= L.days[-1]),
                     vix=v, vix_rel20=v / v20 if v20 == v20 else np.nan, vix_chg=(v / vprev - 1) * 100 if vprev == vprev else np.nan,
                     day_move=(sp / L.idx.close.iloc[j - 1] - 1) * 100, imp_day=S / sp * 100 / math.sqrt(n), vixd=v / math.sqrt(252) * 0.8 if v == v else np.nan))

def exit_val(D, o, k):
    if D["settle"]:
        s = L.spot[D["x"]]; return max(0.0, s - k) if o == "CE" else max(0.0, k - s)
    q = L.q(D["x"], D["e"], o, k); return None if q is None else q["close"]

def by_target(D, o, tgt):
    K = D["ch"][o]["strike"]; m = D["ok"][o]
    if not m.any(): return None
    idx = np.where(m)[0]; j = idx[np.argmin(np.abs(K[idx] - tgt) + 1e-3 * ((K[idx] < tgt) if o == "CE" else (K[idx] > tgt)))]
    return K[j], D["ch"][o]["close"][j]

def by_delta(D, o, target):
    dd = np.abs(D["dl"][o]); m = D["ok"][o] & ~np.isnan(dd)
    if not m.any(): return None
    idx = np.where(m)[0]; j = idx[np.argmin(np.abs(dd[idx] - target))]
    return D["ch"][o]["strike"][j], D["ch"][o]["close"][j]

def trade(D, ce, pe, wing=None):
    if ce is None or pe is None: return None
    legs = [("CE", ce[0], 1, ce[1]), ("PE", pe[0], 1, pe[1])]
    if wing:
        wc = by_target(D, "CE", ce[0] + wing * D["S"]); wp = by_target(D, "PE", pe[0] - wing * D["S"])
        if wc is None or wp is None or wc[0] <= ce[0] or wp[0] >= pe[0]: return None
        legs += [("CE", wc[0], -1, wc[1]), ("PE", wp[0], -1, wp[1])]
    net = 0.0
    for o, k, q, px in legs:
        v = exit_val(D, o, k)
        if v is None: return None
        net += q * (px - v) - 1
    return net

rows = []
def add(fam, var, D, net):
    if net is not None:
        rows.append(dict(fam=fam, var=var, comp="FRI" if D["n"] == 2 else "MON", d=D["d"], e=D["e"], net=net, vix=D["vix"]))

for D in days:
    kc0 = 0.75 if D["n"] == 2 else 0.5
    base_ce = by_target(D, "CE", max(D["c"] + kc0 * D["S"], D["sp"])); base_pe = by_target(D, "PE", min(D["c"] - 1.0 * D["S"], D["sp"]))
    base = trade(D, base_ce, base_pe)
    add("base", "current formula", D, base)
    for kc, kp in itertools.product((0.5, 0.75, 1.0, 1.25, 1.5, 2.0), (0.75, 1.0, 1.25, 1.5, 2.0)):
        add("width", f"call {kc} / put {kp}", D, trade(D, by_target(D, "CE", max(D["c"] + kc * D["S"], D["sp"])), by_target(D, "PE", min(D["c"] - kp * D["S"], D["sp"]))))
    for dc, dp in [(t, t) for t in (0.05, 0.08, 0.10, 0.15, 0.20, 0.25, 0.30)] + [(0.10, 0.15), (0.15, 0.10), (0.15, 0.20), (0.20, 0.15)]:
        add("delta", f"call d{dc} / put d{dp}", D, trade(D, by_delta(D, "CE", dc), by_delta(D, "PE", dp)))
    if D["n"] == 1:
        for w in (0.5, 1.0, 1.5):
            add("wing", f"Mon wings +{w}S", D, trade(D, base_ce, base_pe, wing=w))
    # filters on the current formula (skip = 0 trades)
    filt = {"skip if VIX>=16": D["vix"] >= 16, "skip if VIX>=18": D["vix"] >= 18, "skip if VIX>=20": D["vix"] >= 20,
            "skip if VIX > 1.1x 20d avg": D["vix_rel20"] > 1.1, "skip if VIX > 1.2x 20d avg": D["vix_rel20"] > 1.2,
            "skip if VIX up >5% today": D["vix_chg"] > 5, "skip if VIX up >10% today": D["vix_chg"] > 10,
            "skip if Nifty moved >0.8% today": abs(D["day_move"]) > 0.8, "skip if Nifty moved >1.2% today": abs(D["day_move"]) > 1.2,
            "skip if options cheap vs VIX (ratio<0.85)": (D["imp_day"] / D["vixd"]) < 0.85 if D["vixd"] == D["vixd"] else False}
    for nm, skip in filt.items():
        if base is not None: add("filter", nm, D, 0.0 if skip else base)
    # VIX-scaled width: widen both sides when VIX is above its 20d average
    sc = max(1.0, D["vix_rel20"]) if D["vix_rel20"] == D["vix_rel20"] else 1.0
    add("vixscale", "width x max(1, VIX/VIX20)", D, trade(D, by_target(D, "CE", max(D["c"] + kc0 * sc * D["S"], D["sp"])), by_target(D, "PE", min(D["c"] - 1.0 * sc * D["S"], D["sp"]))))
    sc2 = max(1.0, D["vix_rel20"]) ** 2 if D["vix_rel20"] == D["vix_rel20"] else 1.0
    add("vixscale", "width x max(1, VIX/VIX20)^2", D, trade(D, by_target(D, "CE", max(D["c"] + kc0 * sc2 * D["S"], D["sp"])), by_target(D, "PE", min(D["c"] - 1.0 * sc2 * D["S"], D["sp"]))))

T = pd.DataFrame(rows)
T["era"] = np.where(T.d <= "2025-08-29", "P1", np.where(T.d < "2026-08-03", "P2a", "P2b"))
T.to_csv(os.path.join(OUT, "loss_reduction_trades.csv.gz"), index=False, float_format="%.3f")
print(len(T), "rows;", T.d.min(), "->", T.d.max())
