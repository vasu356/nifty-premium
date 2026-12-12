"""Sensex, Thursday-expiry era only (Sep 2025 ->): the last-days trades the user asked about vs the hold trades.
  Tue -> Wed : strangle sold 2 trading days before expiry, bought back next close           ('strangle dte2', overnight)
  Wed -> Thu : strangle sold 1 trading day before expiry, held into expiry (settles at close) ('strangle dte1')
  for comparison: Tue strangle held to expiry, Mon far put held to expiry.
Metrics per variant: total, avg, win%, best/worst trade, longest win/loss streaks, worst losing streak (sum), max drawdown,
months positive, both halves (Sep25-Feb26 / Mar26->). Points net of 3.25/leg; Rs = x20."""
import os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(ROOT, "results", "sensex")
pd.set_option("display.width", 300); pd.set_option("display.max_rows", 300)
T = pd.read_csv(os.path.join(R, "strategy_trades.csv.gz")); H = pd.read_csv(os.path.join(R, "hold_trades.csv.gz"))
T = T[T.d >= "2025-09-01"]; H = H[(H.d >= "2025-09-01") & (H.wing == 0) & (H.stop == 0)]
def streaks(v):
    best_w = best_l = cw = cl = 0; worst_run = run = 0.0
    for x in v:
        if x > 0: cw += 1; cl = 0; run = 0.0
        else: cl += 1; cw = 0; run += x; worst_run = min(worst_run, run)
        best_w = max(best_w, cw); best_l = max(best_l, cl)
    return best_w, best_l, worst_run
def m(g):
    g = g.sort_values("d"); v = g.net.values; eq = np.cumsum(v); w, l, wr = streaks(v); mo = g.groupby(g.d.str[:7]).net.sum()
    h1 = g[g.d <= "2026-02-28"].net.sum(); h2 = g[g.d > "2026-02-28"].net.sum()
    return pd.Series(dict(n=len(v), total=v.sum(), Rs=v.sum() * 20, avg=v.mean(), win=(v > 0).mean() * 100, best=v.max(), worst=v.min(),
                          win_streak=w, loss_streak=l, worst_loss_run=wr, max_dd=(eq - np.maximum.accumulate(eq)).min(), months_pos=f"{(mo > 0).sum()}/{len(mo)}", H1=h1, H2=h2))
cols = ["var", "n", "total", "Rs", "avg", "win", "best", "worst", "win_streak", "loss_streak", "worst_loss_run", "max_dd", "months_pos", "H1", "H2"]
out = {}
for fam, label in (("strangle dte2", "TUE -> WED (sell Tue, buy back Wed close)"), ("strangle dte1", "WED -> THU (sell Wed, into Thu expiry)")):
    S = T[T.fam == fam].groupby("var").apply(m).reset_index(); S["both_halves_pos"] = (S.H1 > 0) & (S.H2 > 0); out[fam] = S
    print(f"\n################ {label}: {len(S)} strike settings tested; positive overall: {(S.total > 0).sum()}; positive in both halves: {S.both_halves_pos.sum()}")
    print("-- best 10 by total:"); print(S.nlargest(10, "total")[cols].round(1).to_string(index=False))
    print("-- best 6 by smallest max drawdown among those with total > 0:"); print(S[S.total > 0].nlargest(6, "max_dd")[cols].round(1).to_string(index=False))
    print("-- the current Nifty-style setting call 0.5 / put 1.0 / shift 0.15 for reference:"); print(S[S["var"] == "call 0.5 / put 1.0 / shift 0.15"][cols].round(1).to_string(index=False))
print("\n################ For comparison (same period): hold-to-expiry trades")
for fam, var in (("strangle hold dte2", "call 2.0 / put 2.0"), ("strangle hold dte2", "call 1.5 / put 1.5"), ("far put dte3", "put 2.5xS"), ("far put dte2", "put 2.5xS"), ("strangle hold dte3", "call 1.5 / put 1.5")):
    g = H[(H.fam == fam) & (H["var"] == var)]
    r = m(g); print(f"{fam:20s} {var:20s}", {k: (round(v, 1) if isinstance(v, (int, float, np.floating)) else v) for k, v in r.items()})
for fam, S in out.items(): S.to_csv(os.path.join(R, f"lastdays_{fam.replace(' ', '_')}.csv"), index=False, float_format="%.2f")
