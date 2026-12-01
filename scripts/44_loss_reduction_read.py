"""Summaries for 43_loss_reduction.py: total, worst trade, big losses, max drawdown, by era, for Fri, Mon and both."""
import os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(ROOT, "results", "manual")
pd.set_option("display.width", 290); pd.set_option("display.max_rows", 400)
T = pd.read_csv(os.path.join(R, "loss_reduction_trades.csv.gz"))
def m(g):
    g = g.sort_values("d"); eq = g.net.cumsum(); traded = (g.net != 0)
    return pd.Series(dict(n=int(traded.sum()), net=g.net.sum(), worst=g.net.min(), big_losses=int((g.net < -100).sum()), loss_sum=g.net[g.net < 0].sum(), dd=(eq - eq.cummax()).min()))
def table(comp):
    x = T if comp == "BOTH" else T[T.comp == comp]
    out = []
    for (fam, var), g in x.groupby(["fam", "var"]):
        r = {"fam": fam, "var": var}
        for era in ("P1", "P2a", "P2b"):
            s = m(g[g.era == era]); r.update({f"{era}_{k}": v for k, v in s.items()})
        out.append(r)
    o = pd.DataFrame(out)
    o["all_net"] = o.P1_net + o.P2a_net + o.P2b_net; o["all_big"] = o.P1_big_losses + o.P2a_big_losses + o.P2b_big_losses
    o["worst_all"] = o[["P1_worst", "P2a_worst", "P2b_worst"]].min(axis=1)
    return o
cols = ["fam", "var", "P1_net", "P1_worst", "P1_dd", "P2a_net", "P2a_worst", "P2a_dd", "P2b_net", "P2b_worst", "P2b_big_losses", "P2b_dd", "all_net", "all_big", "worst_all"]
for comp in ("FRI", "MON"):
    o = table(comp); base = o[o.fam == "base"]
    print(f"\n################ {comp}  (P1 = 2021-Aug25, P2a = Sep25-Jul26, P2b = Aug 3 2026 -> 30 Nov 2026)")
    print("-- current:"); print(base[cols].round(0).to_string(index=False))
    for fam in ("filter", "vixscale", "wing", "delta"):
        if (o.fam == fam).any(): print(f"-- {fam}:"); print(o[o.fam == fam].sort_values("all_net", ascending=False)[cols].round(0).to_string(index=False))
    w = o[o.fam == "width"]
    print("-- width grid: top 10 by fewest big losses then net (all eras):"); print(w.sort_values(["all_big", "all_net"], ascending=[True, False]).head(10)[cols].round(0).to_string(index=False))
    print("-- width grid: top 8 by net (all eras):"); print(w.nlargest(8, "all_net")[cols].round(0).to_string(index=False))
    o.to_csv(os.path.join(R, f"loss_reduction_summary_{comp}.csv"), index=False, float_format="%.2f")
