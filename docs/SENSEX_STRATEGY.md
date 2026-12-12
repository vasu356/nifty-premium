# Sensex weekly option-selling strategy (as of 12 Dec 2026)

This was built from scratch with the same method as the Nifty 50 strategy (`docs/NIFTY50_STRATEGY.md`), on BSE data.
The scripts are `scripts/45` to `51`, and the results are in `results/sensex/`.

## 1. Data and setup

| Item | Value |
|---|---|
| Option data | BSE derivatives bhavcopy, SENSEX index options, **15 May 2023 to 11 Dec 2026** (889 days, 204 expiries). Weekly Sensex options were relaunched by BSE in May 2023; before that they were almost untraded, so 2021–22 can't be tested |
| Index data | Sensex daily OHLC (Yahoo ^BSESN, matches BSE's own underlying value exactly) |
| Option price used | BSE closing price, which is a calculated close (equal to the settlement price) and not the last trade; same idea as NSE |
| Lot size | **20** (lot 10 until Dec 2024; **25 for contracts from Jan 2027**) |
| Strike step | 100 |
| Charges | ₹65 per leg per lot = **3.25 Sensex points per leg** at lot 20 (2.6 at lot 25) |

**Expiry day history** (tested separately):

| Period | Expiry day |
|---|---|
| May 2023 to Dec 2024 | Friday |
| Jan to Aug 2025 | Tuesday |
| **Sep 2025 onward** | **Thursday** (the previous trading day if Thursday is a holiday) |

**Count days to expiry in trading days.** With Thursday expiry, 2 days before is **Tuesday** and 3 days before is **Monday**.

**Realism:**
- **Strikes are picked from the Sensex value at 3:29 PM** (3:14 PM before 7 Dec 2026). Historical values are estimated as the Sensex close scaled by Nifty's own move between that minute and the close. Checked against real Sensex minute data, the error is about 75 points, against about 108 for using the official close.
- **Trades use BSE closing prices.**
- **Expiry legs settle at intrinsic value** on the Sensex close.

## 2. What was tested

About 40,000 simulated trades, in three groups:

- **Leg-level decay map:**
  - Days to expiry 1 to 6, call and put separately, 0.25 to 3× S from the Sensex reading.
  - Exit at the next close or at expiry.
- **Strangles:**
  - Overnight strangles 1 and 2 days before expiry: 84 strike settings each, with and without the trend shift.
  - Strangles held to expiry, from 2, 3 and 4 days before.
  - Each with optional close-based exits (2× or 3× the credit) and optional protective wings (0.5 or 1.0×S).
- **Far options and portfolios:**
  - Far puts (1.5 to 3.0×S) and far calls (2.0 to 3.0×S) held to expiry, from 2 to 5 days before.
  - Weekly portfolios, with pain checks: worst week, max drawdown, and how many average months of profit they wipe out.
  - Joint risk with the Nifty plan.

**Key findings:**

| Idea | Result |
|---|---|
| **Overnight strangles** (the Nifty Fri/Mon style) | **Don't work on Sensex.** 1 day before: only 7 of 84 settings positive in all 3 periods, with drawdowns larger than the profit. 2 days before: none positive in all 3 |
| **Strangles held to expiry** | **Work in all 3 periods** (every setting tested) |
| **Far puts held to expiry** | **Most consistent.** 2.5×S from 3 days before: 99.4% winners, worst trade −279 points |
| Far calls | Small and inconsistent; skip |
| Protective wings | Destroy the profit (same as Nifty) |
| Exits at 2×/3× credit | Hurt the far puts. They helped some 3- and 4-day-before strangles, but the 2-days-before strangle is best without them |

## 3. The strategy (Plan B, recommended)

**Read at 3:29 PM on the trade day:**
- **Sensex** = the live Sensex value.
- **S** = ATM call + ATM put of the **nearest (Thursday) expiry**.
- **Centre** = Sensex + 0.15 × (Sensex − official close 5 trading days ago).

Round strikes to the nearest 100. Sell with limit orders between **3:30 and 3:40 PM**.

| Days to expiry | Usual day | Trade | Strikes | Exit |
|---|---|---|---|---|
| 3 | **Monday** | **Sell 1 put** | **Sensex − 2.5 × S** | Hold to expiry, no stop |
| 2 | **Tuesday** | **Sell call + put** | call **centre + 2.0 × S**, put **centre − 2.0 × S** | **Hold to Thursday's expiry**, no stop |

**On expiry Thursday:** if a leg is in the money near the end, buy it back before trading in expiring contracts stops (3:30 PM on NSE; check BSE's cut-off in the app). Otherwise let it expire.

**Worked examples (expiry Thu 10 Dec 2026):**
- **Mon 7 Dec:** Sensex 84,232, S = 1,033.5. Put target 81,648, so **sell 81600 PE at ₹25.80**. It expired worthless: **+22.6 points** after charges.
- **Tue 8 Dec:** Sensex 84,397, S = 933.9, centre 84,384.
  - **Call:** 86,252, so **86300 CE at ₹29.55**.
  - **Put:** 82,516, so **82500 PE at ₹20.35**.
  - Sensex settled at 83,840, both expired: **+43.4 points**.

## 4. Results (Plan B, 1 lot each, Sensex points net of charges; ₹ at lot 20)

| Period | Net points | ₹ | Months positive | Worst week | Max drawdown |
|---|---|---|---|---|---|
| All, May 2023 to Dec 2026 | **+12,378** | **₹2.48L** | 40/44 | −1,214 (−₹24k, 4 Oct 2024) | −1,214 |
| Friday-expiry era 2023–24 | +3,665 | ₹0.73L | 18/21 | −1,214 | −1,214 |
| Tuesday-expiry era 2025 | +3,754 | ₹0.75L | 8/8 | −140 | −140 |
| **Thursday-expiry era, Sep 2025 to now** | **+4,960** | **₹0.99L** | **15/16** | −585 (−₹11.7k, 9 Jul 2026) | −585 |

**By year:**

| Year | Net points |
|---|---|
| 2023 (from May) | +297 |
| 2024 | +3,351 |
| 2025 | +4,713 |
| 2026 | +4,018 |

**By part, since Sep 2025:**
- **Tuesday strangle:** +2,911 points, 94% winners, average credit about ₹75.
- **Monday far put:** +2,049 points, **100% winners**, average credit about ₹32.

**Pain:** the worst week ever cost about 4.3 average months of profit. Since Sep 2025 the worst week cost 1.9 months.

**Selection check:** both halves of the Thursday era were positive (+1,742 for Sep 2025 to Feb 2026, +3,217 for Mar to Dec 2026).

**With lot 25** (contracts from Jan 2027), the rupee figures scale by about 1.25×.

## 5. Optional higher-profit version (Plan H)

**Add a Friday strangle** (4 trading days before the Thursday expiry):
- **Strikes:** call centre + 1.5 × S, put centre − 2.0 × S.
- **Exit:** hold to expiry, but **buy back at any day's close if the cost to close reaches 2× the credit**.

| Plan H | Value |
|---|---|
| All history | ₹4.44L |
| Months positive | 39/44 |
| Worst week | −₹27k |
| Since Sep 2025 | ₹1.71L, worst week −₹17.8k |

More profit, but 34 losing weeks out of 186 (against 12 for Plan B), and it needs a daily check of closing prices.

## 6. Running Sensex together with Nifty

Since Sep 2025, Nifty and Sensex weekly P&L correlation is only **0.10 to 0.23**: different expiry days, different big-move days.

| ₹ per lot of each position, Sep 2025 onward | Total | Avg per month | Worst week | Max drawdown |
|---|---|---|---|---|
| Nifty plan alone | ₹2.27L | ₹14.2k | −₹15.0k | −₹27.4k |
| **Nifty + Sensex Plan B** | **₹3.26L** | ₹20.4k | −₹19.8k | **−₹23.6k** |

Adding Sensex Plan B raised profit by about 44% and *reduced* the combined drawdown.

**A week running both:**

| Day | Nifty | Sensex |
|---|---|---|
| Mon | Strangle, held into Tue expiry | Far put |
| Tue | (Nifty expiry) | Strangle, held to Thu |
| Wed | Far put | — |
| Thu | Far put | (Sensex expiry) |
| Fri | Strangle | — |

## 7. Risks

- **Short history:** 3.6 years, including only 15 months on Thursday expiry.
- **No market crash in the sample.** The worst Sensex day in the data was 4 Jun 2024, the election-results day, a Tuesday in the Friday-expiry era.
- **Holding to expiry means mid-week swings.** A far put can briefly be worth 10 to 30× its premium before expiring worthless.
- **Margin:** check margin for naked Sensex puts and strangles.
- **Size:** keep to 1 lot.
- **Thin early data:** strikes far from Sensex were thinly traded in 2023, and trades whose target strike had no trade within 0.4% of the target were skipped.
