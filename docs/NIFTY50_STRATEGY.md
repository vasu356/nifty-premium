# Nifty 50 weekly option-selling strategy (final, as of 12 Dec 2026)

This is the strategy we trade. It is backed by the research in this repo (`scripts/`, `results/`).
`docs/TRADING_CHECKLIST.md` has extra worked examples, and `docs/HANDOFF_PROMPT.md` has the full research history.

## 1. Market setup

| Item | Value |
|---|---|
| Instrument | Nifty 50 weekly index options (NSE), lot size **65** |
| Weekly expiry | **Tuesday**; if Tuesday is a holiday, the previous trading day |
| Days to expiry | Counted in **trading days**, so holidays shift every trade day automatically |
| Broker / charges assumed | HDFC Sky; **₹130 per 2-leg round trip = 1 point per leg per lot** |

## 2. Daily timing (from Mon 7 Dec 2026)

- **Nifty updates live until 3:29 PM.** A closing auction then runs 3:30 to 3:40, and the official close prints at about 3:30.
  This was confirmed on 7 Dec 2026 from minute data.
- **F&O trading ends at 3:45 PM.** On expiry day, the expiring contracts stop at **3:30 PM** and settle on a 30-minute average.

| Time | Action |
|---|---|
| **3:29 PM** | Read **Nifty** (live index), **S** and **India VIX** |
| **3:30 to 3:42 PM** | Place the trades with **limit orders** at the mid price; move ₹0.50 if not filled; use the bid (sell) or ask (buy) in the last 2 to 3 minutes |
| Expiry day | Do any buy-backs **before 3:30 PM** |

**Never use the official close or the options-implied Nifty to pick strikes.** The close is known too late, and the options-implied level tested worst.
(Between 3 Aug and 4 Dec 2026, Nifty froze at 3:15, so the reading time was 3:14 PM.)

## 3. Inputs

- **Nifty** = the live Nifty 50 at 3:29 PM.
- **S** = ATM call + ATM put of the nearest expiry (ATM = strike nearest to Nifty).
- **Centre** = Nifty + 0.15 × (Nifty − official close 5 trading days ago).

Round every strike to the nearest 50; if exactly halfway, take the strike further from Nifty.

## 4. The trades (1 lot each)

| Trading days to expiry | Usual day | Trade | Strikes | Exit |
|---|---|---|---|---|
| 5 | Tue (expiry day) | **None** (optional far put later) | (Nifty − 2.5×S) | (hold to expiry) |
| 4 | Wed | **Sell 1 put** | **Nifty − 2.5 × S** | Hold to expiry, no stop |
| 3 | Thu | **Sell 1 put** | **Nifty − 2.5 × S** | Hold to expiry, no stop |
| 2 | Fri | **Sell call + put** | call **centre + 1.5 × S**, put **centre − 1.25 × S** | **Buy back at the next day's close** (Mon), even at a small loss |
| 1 | Mon | **Sell call + put**, but **skip if India VIX > 1.10 × its 20-day average** | call **centre + 0.5 × S**, put **centre − 1.0 × S** | Hold into expiry; buy back a leg before 3:30 PM on expiry day if it is in the money or within about 100 points of Nifty |

## 5. Expected results

Realistic backtest: live-minute Nifty, NSE closing prices, charges included, 1 lot per position.

| Component | Period | Net points | Notes |
|---|---|---|---|
| Fri + Mon (new rules) | 1 Sep 2025 to 30 Nov 2026 | **+2,533** | Old rules +2,212. Trades losing over 100 points fell from 9 to 4, the worst trade from −486 to −248, and the max drawdown from −794 to −341 |
| Wed + Thu far puts | 2 Sep 2025 to 27 Nov 2026 | **+957** (≈ ₹62k) | 124 of 126 won; worst −176 (Sep 2026); 13 of 15 months positive |
| Fri (old rule) | 2021 to Nov 2026 | +2,045 | New rule +1,971: about the same profit, with big losses down from 12 to 4 |
| Mon (with VIX skip) | 2021 to Nov 2026 | +5,439 | Without the skip +5,716: about the same, with big losses down from 28 to 19 and the worst from −511 to −384 |

**Pain points to expect:**
- **Bad weeks:** a 500-point Nifty move overnight can cost 100 to 250 points on Friday or Monday (₹6k to ₹16k per lot).
- **Far puts:** one far-put week in a crash can cost about 166 points. A single far put once went from ₹9 to ₹409 mid-week before recovering.
- **Tail risk:** no 2020-style crash is in the data.
- **Sizing:** 1 lot each. Check the margin for naked far puts first.

## 6. Change history

| Date | Change | Why |
|---|---|---|
| Nov 2025 | Base formula: call centre + 0.75S, put centre − 1.0S, on Fri + Mon | Best of about 900 strike-rule variants, held up out of sample |
| 17 Nov 2026 | Far puts on Wed/Thu (2.5×S below Nifty) | Positive in every year 2021 to 2026, on every entry day |
| 17 Nov 2026 | Read live Nifty at the last live minute | Closing auction since 3 Aug 2026 |
| 17 Nov 2026 | Monday call moved closer to centre + 0.5S | Better in all three periods (+724 points over 610 trades) |
| 1 Dec 2026 | Friday widened to 1.5S / 1.25S; Monday skipped when VIX > 1.10 × 20-day average | Cut big losses while keeping profit (`scripts/43`) |
| 7 Dec 2026 | Reading time 3:29 PM | NSE timing change confirmed |

## 7. Rejected ideas (don't redo)

| Group | Idea | Result |
|---|---|---|
| Strike choice | Fixed-premium strikes (₹10 to ₹100) | Much worse |
| | Delta-based strikes | Less profit |
| | Strikes from a forecast range | No gain |
| Protection and exits | Wings (iron condors) | Kill most of the profit |
| | Stops and take-profits | Worse |
| | Holding Friday's position into Tuesday | Worse tail |
| Extra trades | Overnight trades on Tue/Wed/Thu | Lose |
| | Next-week expiries | Weak |
| | Option buying (any day) | About break-even at best |
| | Selling only the call | A bet on direction |
| Signals and filters | Direction or range prediction from patterns and ML | No usable edge |
| | VIX-level filters, skipping after a big day | Skip too many good trades |

## 8. Where the code is

| Area | Scripts |
|---|---|
| Data | `scripts/01_download.py`, `02_build.py`, `14_download_nifty.py` |
| Final tests | `38` to `44` (final grid, plans, far-put report, Fri/Mon report, loss reduction) |
| Engine | `scripts/08_strategy_lab.py` |
