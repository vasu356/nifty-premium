"""Sensex hold-to-expiry trades with protection: strangles (dte 2/3/4) and far puts (dte 2..5), optional close-based stop
(exit at a day's close once cost-to-close >= mult x credit) and optional long wings (w x S beyond each short strike).
Same realistic inputs as 47_sensex_research.py. Writes results/sensex/hold_trades.csv.gz."""
import os, sys, importlib, itertools, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
R47 = importlib.import_module("47_sensex_research")      # re-uses L, ctx, pick, value, settle_day, CH
L, ctx, pick, value, settle_day, CH = R47.L, R47.ctx, R47.pick, R47.value, R47.settle_day, R47.CH
OUT = R47.OUT
def run(c, legs, stop):
    """legs: list of (opt, strike, qty(+1 short / -1 long), entry). Returns (net, exit_day, credit, worst_mtm)."""
    e = c["e"]
    if e > L.days[-1]: return None
    sd = settle_day(e); path = [x for x in L.days[L.pos[c["d"]] + 1:] if x <= sd]
    if not path or path[-1] != sd: return None
    credit = sum(q * px for _, _, q, px in legs); worst = 0.0
    for x in path:
        vals = [value(x, e, o, k) for o, k, _, _ in legs]
        if any(v is None for v in vals): return None
        cost = sum(q * v for (_, _, q, _), v in zip(legs, vals)); worst = min(worst, credit - cost)
        if stop and x != sd and cost >= stop * credit:
            return credit - cost - CH * len(legs), x, credit, worst
    return credit - cost - CH * len(legs), sd, credit, worst
rows = []
for c in ctx:
    n = c["n"]; cen = c["rd"] + 0.15 * c["ch5"]
    if n in (2, 3, 4):
        for (kc, kp), w, st in itertools.product(((1.0, 1.25), (1.25, 1.5), (1.5, 1.5), (1.5, 2.0), (2.0, 2.0)), (None, 0.5, 1.0), (None, 2.0, 3.0)):
            ce = pick(c["d"], c["e"], "CE", max(cen + kc * c["S"], c["rd"])); pe = pick(c["d"], c["e"], "PE", min(cen - kp * c["S"], c["rd"]))
            if ce is None or pe is None: continue
            legs = [("CE", ce[0], 1, ce[1]), ("PE", pe[0], 1, pe[1])]
            if w:
                wc = pick(c["d"], c["e"], "CE", ce[0] + w * c["S"]); wp = pick(c["d"], c["e"], "PE", pe[0] - w * c["S"])
                if wc is None or wp is None or wc[0] <= ce[0] or wp[0] >= pe[0]: continue
                legs += [("CE", wc[0], -1, wc[1]), ("PE", wp[0], -1, wp[1])]
            r = run(c, legs, st)
            if r: rows.append(dict(fam=f"strangle hold dte{n}", var=f"call {kc} / put {kp}", wing=w or 0, stop=st or 0, d=c["d"], e=c["e"], era=c["era"], net=r[0], exit=r[1], credit=r[2], worst_mtm=r[3]))
    if n in (2, 3, 4, 5):
        for m, st in itertools.product((2.0, 2.5, 3.0), (None, 3.0)):
            pe = pick(c["d"], c["e"], "PE", c["rd"] - m * c["S"])
            if pe is None: continue
            r = run(c, [("PE", pe[0], 1, pe[1])], st)
            if r: rows.append(dict(fam=f"far put dte{n}", var=f"put {m}xS", wing=0, stop=st or 0, d=c["d"], e=c["e"], era=c["era"], net=r[0], exit=r[1], credit=r[2], worst_mtm=r[3]))
H = pd.DataFrame(rows); H.to_csv(os.path.join(OUT, "hold_trades.csv.gz"), index=False, float_format="%.3f")
print(len(H), "rows")
pd.set_option("display.width", 280); pd.set_option("display.max_rows", 300)
def st(g):
    g = g.sort_values("d"); eq = g.net.cumsum()
    return pd.Series(dict(n=len(g), FRI=g[g.era == "FRI"].net.sum(), TUE=g[g.era == "TUE"].net.sum(), THU=g[g.era == "THU"].net.sum(), total=g.net.sum(),
                          win=(g.net > 0).mean() * 100, worst=g.net.min(), dd=(eq - eq.cummax()).min(), big=int((g.net < -300).sum()), worst_mtm=g.worst_mtm.min()))
S = H.groupby(["fam", "var", "wing", "stop"]).apply(st).reset_index()
S["eras_pos"] = (S[["FRI", "TUE", "THU"]] > 0).sum(axis=1); S["dd_over_total"] = (-S.dd / S.total).round(2)
S.to_csv(os.path.join(OUT, "hold_summary.csv"), index=False, float_format="%.2f")
for fam in sorted(S.fam.unique()):
    x = S[S.fam == fam].sort_values("total", ascending=False)
    print(f"\n##### {fam}"); print(x.round(1).to_string(index=False))
