"""Sensex weekly plans built from results/sensex/hold_trades.csv.gz. Week = expiry. Pain metrics:
worst week, max drawdown, and how many average months of profit the worst week / drawdown would wipe out.
Points are Sensex points net of 3.25 pts per leg; Rs = points x 20 (current lot; x25 from Jan 2027 contracts)."""
import os, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(ROOT, "results", "sensex")
pd.set_option("display.width", 280); pd.set_option("display.max_rows", 200)
H = pd.read_csv(os.path.join(R, "hold_trades.csv.gz"))
def piece(fam, var, wing=0, stop=0):
    x = H[(H.fam == fam) & (H["var"] == var) & (H.wing == wing) & (H.stop == stop)].copy(); x["piece"] = f"{fam} {var}" + (f" stop{stop:g}x" if stop else ""); return x
S2 = piece("strangle hold dte2", "call 2.0 / put 2.0")
S2b = piece("strangle hold dte2", "call 1.5 / put 1.5")
S3 = piece("strangle hold dte3", "call 1.5 / put 1.5", stop=3.0)
S4 = piece("strangle hold dte4", "call 1.5 / put 2.0", stop=2.0)
P3 = piece("far put dte3", "put 2.5xS"); P3w = piece("far put dte3", "put 3.0xS")
P4 = piece("far put dte4", "put 3.0xS"); P2 = piece("far put dte2", "put 2.5xS"); P5 = piece("far put dte5", "put 2.5xS")
PLANS = {
 "A  Tue strangle 2.0/2.0 (dte2, hold)": [S2],
 "B  A + Mon far put 2.5S (dte3)": [S2, P3],
 "C  B + Fri far put 3.0S (dte4)": [S2, P3, P4],
 "D  Mon strangle 1.5/1.5 stop3x (dte3) + Tue strangle 2.0/2.0": [S3, S2],
 "E  Fri strangle 1.5/2.0 stop2x (dte4) + Tue strangle 2.0/2.0": [S4, S2],
 "F  far puts only: Fri 3.0S + Mon 2.5S + Tue 2.5S": [P4, P3, P2],
 "G  Mon far put 2.5S only": [P3],
}
def summary(t, lo="0000", hi="9999"):
    t = t[(t.d >= lo) & (t.d <= hi)]
    wk = t.groupby("e").net.sum(); mo = t.groupby(t.e.str[:7]).net.sum(); eq = wk.cumsum(); dd = (eq - eq.cummax()).min()
    avg_m = mo.mean()
    return dict(trades=len(t), net=round(t.net.sum()), rupees_L=round(t.net.sum() * 20 / 1e5, 2), avg_month=round(avg_m), worst_week=round(wk.min()),
                weeks_neg=f"{(wk < 0).sum()}/{len(wk)}", worst_month=round(mo.min()), months_pos=f"{(mo > 0).sum()}/{len(mo)}", max_dd=round(dd),
                worst_week_in_months=round(-wk.min() / avg_m, 1) if avg_m > 0 else np.nan, dd_in_months=round(-dd / avg_m, 1) if avg_m > 0 else np.nan)
for per, lo, hi in (("ALL May 2023 -> Dec 2026", "0000", "9999"), ("Thursday-expiry era Sep 2025 -> now", "2025-09-01", "9999"),
                    ("Fri-expiry era 2023-24", "0000", "2024-12-31"), ("Tue-expiry era Jan-Aug 2025", "2025-01-01", "2025-08-31")):
    print(f"\n===== {per}")
    print(pd.DataFrame([dict(plan=k, **summary(pd.concat(v), lo, hi)) for k, v in PLANS.items()]).to_string(index=False))
print("\n===== yearly net points (by expiry year)")
print(pd.DataFrame({k[:1]: pd.concat(v).groupby(pd.concat(v).e.str[:4]).net.sum() for k, v in PLANS.items()}).round(0).to_string())
print("\n===== Thursday-expiry era halves (selection check): Sep25-Feb26 | Mar26-now")
for k, v in PLANS.items():
    t = pd.concat(v); a = t[(t.d >= "2025-09-01") & (t.d <= "2026-02-28")].net.sum(); b = t[t.d > "2026-02-28"].net.sum(); print(f"  {k:62s} {a:8.0f} | {b:8.0f}")
for key in ("B", "D"):
    nm = [k for k in PLANS if k.startswith(key)][0]; t = pd.concat(PLANS[nm]); t = t[t.d >= "2025-09-01"]
    M = t.pivot_table(index=t.e.str[:7], columns="piece", values="net", aggfunc="sum").fillna(0).round(0); M["total"] = M.sum(axis=1); M["Rs (lot 20)"] = (M.total * 20).round(0); M["cumulative"] = M.total.cumsum()
    print(f"\n===== plan {nm}: month by month since Sep 2025 (by expiry month)"); print(M.to_string())
    wk = t.groupby("e").net.sum(); print("worst 5 weeks:", wk.nsmallest(5).round(0).to_dict())
fig, ax = plt.subplots(figsize=(11, 5))
for k, v in PLANS.items():
    t = pd.concat(v); eq = t.groupby("e").net.sum().cumsum(); eq.index = pd.to_datetime(eq.index); ax.plot(eq.index, eq.values * 20 / 1e5, label=k, lw=1.5)
for d, lab in (("2025-01-01", "Tue expiry"), ("2025-09-01", "Thu expiry")): ax.axvline(pd.Timestamp(d), color="grey", ls="--", lw=.8); ax.text(pd.Timestamp(d), ax.get_ylim()[1] * 0.95, lab, fontsize=8, color="grey")
ax.set_title("Sensex plans: cumulative net Rs lakh per lot (lot 20), May 2023 -> Dec 2026"); ax.grid(alpha=.3); ax.legend(fontsize=7, loc="upper left")
plt.tight_layout(); os.makedirs(os.path.join(ROOT, "results", "charts"), exist_ok=True); plt.savefig(os.path.join(ROOT, "results", "charts", "sensex_plans_equity.png"), dpi=130); print("chart saved")
