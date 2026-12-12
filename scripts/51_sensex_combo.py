"""Extra Sensex combos + joint risk with the Nifty plan (Sep 2025 -> now), in rupees per lot (Nifty lot 65, Sensex lot 20).
Weeks are calendar (ISO) weeks of the expiry date, so Nifty (Tue) and Sensex (Thu) expiries of the same week are summed."""
import os, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(ROOT, "results")
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 100)
H = pd.read_csv(os.path.join(R, "sensex", "hold_trades.csv.gz"))
def piece(fam, var, stop=0): return H[(H.fam == fam) & (H["var"] == var) & (H.wing == 0) & (H.stop == stop)].copy()
S2 = piece("strangle hold dte2", "call 2.0 / put 2.0"); S4 = piece("strangle hold dte4", "call 1.5 / put 2.0", 2.0); P3 = piece("far put dte3", "put 2.5xS")
SX = {"Sensex B (Tue strangle + Mon put)": [S2, P3], "Sensex E (Fri strangle stop2x + Tue strangle)": [S4, S2], "Sensex H = E + Mon put": [S4, S2, P3]}
def stats(t, unit):
    wk = t.groupby("wk").rs.sum(); mo = t.groupby("mo").rs.sum(); eq = wk.cumsum()
    return dict(total_Rs=round(t.rs.sum()), avg_month_Rs=round(mo.mean()), worst_week_Rs=round(wk.min()), max_dd_Rs=round((eq - eq.cummax()).min()),
                months_pos=f"{(mo > 0).sum()}/{len(mo)}", weeks_neg=f"{(wk < 0).sum()}/{len(wk)}", worst_week_months=round(-wk.min() / mo.mean(), 1))
def prep(t, lot, date_col="e"):
    t = t.copy(); t["rs"] = t.net * lot; dtc = pd.to_datetime(t[date_col]); t["wk"] = dtc.dt.strftime("%G-W%V"); t["mo"] = t[date_col].str[:7]; return t
print("===== Sensex plans, whole history (May 2023 ->)")
for k, v in SX.items(): print(f"{k:48s}", stats(prep(pd.concat(v), 20), 20))
# Nifty plan pieces (new rules) since Sep 2025
L = pd.read_csv(os.path.join(R, "manual", "loss_reduction_trades.csv.gz"))
nf = L[(L.comp == "FRI") & (L["var"] == "call 1.5 / put 1.25")][["d", "e", "net"]]; nm = L[(L.comp == "MON") & (L["var"] == "skip if VIX > 1.1x 20d avg")][["d", "e", "net"]]
fp = pd.read_csv(os.path.join(R, "manual", "far_put_wed_thu_trades.csv")); fp = fp[fp.status == "settled"].rename(columns={"sell": "d", "expiry": "e"})[["d", "e", "net"]]
NIFTY = prep(pd.concat([nf, nm, fp]), 65); NIFTY = NIFTY[NIFTY.d >= "2025-09-01"]
print("\n===== Since Sep 2025 (both on current expiry days), Rs per 1 lot of each position")
print("Nifty plan (Fri 1.5/1.25 + Mon VIX-skip + Wed/Thu far puts):", stats(NIFTY, 65))
for k, v in SX.items():
    s = prep(pd.concat(v), 20); s = s[s.d >= "2025-09-01"]
    print(f"{k:48s}", stats(s, 20))
    both = pd.concat([NIFTY, s]); print(f"   + Nifty together{'':31s}", stats(both, 1))
    wkN = NIFTY.groupby("wk").rs.sum(); wkS = s.groupby("wk").rs.sum(); j = pd.concat([wkN, wkS], axis=1).fillna(0); j.columns = ["nifty", "sensex"]
    print("   weekly correlation Nifty vs Sensex P&L:", round(j.corr().iloc[0, 1], 2), "| worst 4 joint weeks:", (j.sum(axis=1)).nsmallest(4).round(0).to_dict())
