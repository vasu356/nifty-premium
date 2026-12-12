"""Rank Sensex strategy variants (results/sensex/strategy_trades.csv.gz) by consistency across expiry eras and by pain."""
import os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(ROOT, "results", "sensex")
pd.set_option("display.width", 280); pd.set_option("display.max_rows", 300)
T = pd.read_csv(os.path.join(R, "strategy_trades.csv.gz"))
def stats(g):
    g = g.sort_values("d"); eq = g.net.cumsum(); mo = g.groupby(g.d.str[:7]).net.sum()
    return pd.Series(dict(n=len(g), net=g.net.sum(), avg=g.net.mean(), win=(g.net > 0).mean() * 100, worst=g.net.min(), dd=(eq - eq.cummax()).min(),
                          big=int((g.net < -300).sum()), mpos=(mo > 0).mean() * 100))
rows = []
for (fam, var), g in T.groupby(["fam", "var"]):
    r = {"fam": fam, "var": var}
    for era in ("FRI", "TUE", "THU"):
        s = stats(g[g.era == era]); r.update({f"{era}_{k}": v for k, v in s.items()})
    a = stats(g); r.update({f"ALL_{k}": v for k, v in a.items()})
    r["eras_pos"] = sum(r[f"{e}_net"] > 0 for e in ("FRI", "TUE", "THU"))
    r["min_era_avg"] = min(r["FRI_avg"], r["TUE_avg"], r["THU_avg"])
    r["pain"] = -r["ALL_dd"] / max(r["ALL_net"], 1)          # drawdown as a share of total profit (lower is better)
    rows.append(r)
S = pd.DataFrame(rows); S.to_csv(os.path.join(R, "strategy_rank.csv"), index=False, float_format="%.2f")
cols = ["var", "FRI_net", "FRI_avg", "TUE_net", "TUE_avg", "THU_net", "THU_avg", "THU_win", "THU_worst", "ALL_net", "ALL_worst", "ALL_dd", "ALL_big", "ALL_mpos", "pain", "eras_pos"]
for fam in sorted(S.fam.unique()):
    x = S[S.fam == fam]
    print(f"\n##### {fam}: {len(x)} variants, positive in all 3 eras: {(x.eras_pos == 3).sum()}")
    best = x[x.eras_pos == 3].sort_values("min_era_avg", ascending=False).head(8)
    if len(best): print("-- consistent (all eras positive), sorted by weakest-era average:"); print(best[cols].round(1).to_string(index=False))
    print("-- top 5 by total:"); print(x.nlargest(5, "ALL_net")[cols].round(1).to_string(index=False))
