"""Day-by-day table: Sensex far put sold 3 trading days before the Thursday expiry (usually Monday) at Sensex - 2.5 x S,
held to expiry. Sep 2025 -> latest. Points net of 3.25 charge; Rs at lot 20."""
import os, sys, importlib, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()): R = importlib.import_module("47_sensex_research")
L = R.L; rows = []
for c in R.ctx:
    if c["d"] < "2025-09-01" or c["n"] != 3 or c["e"] > L.days[-1]: continue
    tgt = c["rd"] - 2.5 * c["S"]; k = R.pick(c["d"], c["e"], "PE", tgt)
    if k is None: continue
    sd = R.settle_day(c["e"]); path = [x for x in L.days[L.pos[c["d"]] + 1:] if x <= sd]
    mtm = max(R.value(x, c["e"], "PE", k[0]) or 0 for x in path); low = min(L.spot[x] for x in path)
    v = R.value(sd, c["e"], "PE", k[0]); net = k[1] - v - R.CH
    rows.append(dict(sold=c["d"], day=pd.Timestamp(c["d"]).day_name()[:3], expiry=sd, sensex=round(c["rd"]), S=round(c["S"]), put_strike=int(k[0]),
                     below_pct=round((1 - k[0] / c["rd"]) * 100, 2), premium=k[1], expiry_sensex=round(L.spot[sd]), lowest_close=round(low),
                     cushion=round(low - k[0]), max_value_midweek=round(mtm, 2), settle=v, net_pts=round(net, 2), rupees=round(net * 20)))
T = pd.DataFrame(rows); T["cum_rupees"] = T.rupees.cumsum()
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(T.to_string(index=False))
print(f"\ntrades {len(T)} | wins {(T.net_pts > 0).sum()} | total {T.net_pts.sum():.1f} pts = Rs {T.rupees.sum():,} | avg premium {T.premium.mean():.1f} | avg distance {T.below_pct.mean():.2f}% below"
      f" | smallest cushion {T.cushion.min()} pts | highest mid-week value {T.max_value_midweek.max()}")
M = T.groupby(T.sold.str[:7]).agg(trades=("net_pts", "size"), net_pts=("net_pts", "sum"), rupees=("rupees", "sum")); M["cum_rupees"] = M.rupees.cumsum(); print(M.round(1).to_string())
T.to_csv(os.path.join(R.OUT, "monday_far_put_trades.csv"), index=False)
