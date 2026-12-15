# MNQ Engine — entry logic audit (before the upgrade)

Scope:
- `pine/MNQCore.pine` (all detection logic).
- `pine/MNQ_Engine.pine` (wiring, dashboard).
- The strategy build.

Every finding below comes from reading the code. The line numbers refer to the current commit.

**Nothing here is measured yet.** "Expected effect" means what the logic implies, not a backtest result. The measurement plan is in section 6.

## 1. How a signal is produced today (the chain)

Every step is an AND gate. One failure anywhere means no trade.

| # | Step | Code | Default gate |
|---|---|---|---|
| 1 | A pool exists | `addSwingPool`, `addLevelPool` | 1M swing needs **5 bars** after the high (L=5). 5M swing needs 3 five-minute bars plus the HTF lag (about 15–20 min). |
| 2 | Penetration | `takePenetrated` (Core 622) | > max(1 tick, 0.05×ATR). The pool is **deleted** on penetration. |
| 3 | Sweep resolves | `updateSweep` (Core 702) | Waits for a **reclaim close** |
| 4 | Sweep is "valid" | Core 723–727 | reclaim ≤ **3 bars** AND depth ≤ **1.0×ATR** (ATR frozen at the sweep start) AND (wick ≥ 40% OR reclaim bar closes in the favourable half) AND **RVOL ≥ 1.0** |
| 5 | Setup created | Engine 423 | **Only class 1 (valid).** Unconfirmed (class 2) needs `allowUnconf` (off). Failed breakout (class 3) never becomes a setup. |
| 6 | MSS | Core 1239 | Close beyond the last 1M pivot (L=2) **AND a displacement candle** (body ≥ **1.2×ATR** AND ≥ 60% of range), within 20 bars |
| 7 | FVG | Core 1225–1249 | ≥ max(2 ticks, 0.25×ATR), formed after the sweep, and present by MSS + 2 bars, **otherwise rejected** |
| 8 | Retest | Core 1259 | Price must **pull back** into the FVG edge. With no pullback there is no entry. |
| 9 | Flow check | Core 1386–1389 | Retest est. imbalance ≥ −0.10 AND the **same touch bar** closes in its upper half (est. delta > 0) |
| 10 | Risk | Core 1399 | 0.5×ATR ≤ R ≤ 3.0×ATR, with the stop at the sweep extreme |
| 11 | Score | Core 1416 | ≥ **50** |

The fastest possible signal is about 4 bars after the sweep extreme: sweep, then FVG bar, then retest, then next open. Usually it takes much longer, because steps 6–8 wait for structure, a gap, and a pullback in sequence.

## 2. Problems found

### P1. The score threshold makes it a with-trend-only engine (main cause of "strong bias but no entry")

Points a setup almost always gets: valid sweep 15, plus pool (1M swing 2 / 5M swing 4 / EQ 7 / session 8 / PDH-PWH 10), plus displacement 6, plus FVG 2, plus "retest check passed" 5.
- A typical swing-pool sweep therefore starts at about **30–40**.
- "With-trend + full alignment" adds **15**. Neutral and countertrend setups get **0** HTF points (Core 1351).

So neutral and countertrend setups from swing pools almost never reach 50. That quietly contradicts the decision that HTF bias is information only.

In a strong trend the with-trend setups need a sweep *against* the trend, for example a buy-side sweep in a downtrend. Trends rarely give that, because they make lower highs, not swept highs. **There is no model for a trend pullback at all.** The result: correct direction, no entry.

### P2. Every setup must start with a fully resolved, "valid" sweep

- **Unconfirmed sweeps are dropped by default** (Engine 84, 423). A sweep with good rejection but RVOL 0.9 is discarded completely.
- **Failed breakouts are never traded** (Core 727). A reclaim on bar 4–10 is common on MNQ (a stop run, then a grind back), yet it is treated as worthless.
- **The depth limit uses a frozen ATR** (Core 645). The ATR is taken from the bar before the sweep. At 09:30, 08:30 data and 10:00 data the prior ATR is pre-event (small), so the opening sweep is "too deep" and becomes a failed breakout. **Expected effect: the open is the most active window and the most filtered one.**
- **RVOL is a hard gate.** It should be confidence, not a veto.
- **Rejection is judged on one bar.** The wick is taken from the bar that set the extreme. A two-bar rejection (spike bar, then strong reversal bar) only passes through the "reclaim bar closes in the favourable half" route.

### P3. Liquidity is found too late, and some is missing

- **1M swing pools need 5 bars to confirm** (L=5, Engine 45). A lower high re-tested within 5 minutes is not a pool yet, so that "local sweep" is invisible.
- **5M swings arrive 15–20 minutes late** (L=3 on 5m, plus the request lag).
- **No overnight high/low** (18:00–09:30 Globex). Asia and London are separate pools, but the overnight extreme is often a different level.
- **A pool is deleted on any penetration** (Core 498/567 path via `takePenetrated`), even when the event ends as a breakout continuation. A level that is broken and then re-swept (a second sweep) cannot be detected.

### P4. MSS is coupled to displacement, and to a single big candle

- **MSS needs a single candle with body ≥ 1.2×ATR** (Core 1239). Many clean reversals on MNQ are 2–4 medium candles: a stair-step through structure with no 1.2×ATR candle. Result: "No MSS with a displacement candle within 20 bars".
- **The ATR is measured on the previous bar.** In a fast tape a 1.2×ATR candle needs an even bigger candle than in a quiet tape.
- **The MSS level is the last L=2 pivot.** When the drop into the sweep was a straight line, that pivot sits at the start of the leg, so **MSS confirms after most of the reversal is done.**

### P5. FVG is mandatory, and so is a pullback into it

- **No FVG means rejection** (Core 1249). A V-reversal with overlapping candles has no gap, so it is rejected even with a clear MSS. IFVG (an inverted FVG on the swept side) is not used at all.
- **Entry needs a retest of the FVG** (Core 1259). The strongest moves often never come back to the gap. **The best runners are missed by construction.** This is the "waiting for the whole move" effect, from the other side: the move happens without you.

### P6. The flow check needs the touch bar itself to close strong

The entry bar must both trade into the FVG and close in its upper half (Core 1386; est. delta > 0 means close above the bar's midpoint). A retest bar that wicks in and closes mid-range fails. The setup then waits for another touch, which may not come before the FVG is mitigated or expires.

### P7. The risk window rejects good trades at both ends

- **R is capped at 3×ATR from a prior-bar ATR** (Core 1399). After a large displacement, the distance from the FVG retest back to the sweep extreme often exceeds that, so it is skipped.
- **There is no alternative structural stop**, for example below the FVG or below the MSS swing for confirmed entries. The only choices are the sweep extreme or the FVG far edge (an input), and neither is chosen per setup.

### P8. Targets and room

- **TP1 is fixed at 1R** (Core 1405). You asked for a 1.5R minimum.
- **There is no "room to target" check.** A signal can fire with an opposing pool 0.6R away.

### P9. One setup per side, replaced by any newer sweep

A newer same-side sweep retires an armed setup, even one that is still valid (Engine 643). In a choppy low this can cancel the better, earlier setup.

### P10. Missing inputs you asked for

There is no VWAP, no 5M structure context (5M is used only for swing pools), no market regime (trend vs range), no IFVG, no continuation model, and no A+/A/B grades.

### P11. The dashboard does not say what is missing

- `"waiting for a valid sweep"` (Engine 836) shows whenever there is no active setup.
- It does not say that the last sweep was rejected as unconfirmed (RVOL 0.86) or as a failed breakout (reclaim on bar 5).
- It does not say how far price is from the nearest pool, or whether a continuation is available.

### P12. What is already right (keep it)

- No repaint and no lookahead: the HTF `[1]` + `lookahead_on` pattern, confirmed-bar logic, and self-check counters.
- Stops at real structure (the sweep extreme).
- One entry per setup ID, and setup IDs in alerts.
- Reasons attached to every rejection.
- Estimated flow labelled as estimated.
- Commission and slippage in the strategy, with stats by trend tag and by sample half.

## 3. Conflicts with your earlier decisions (need a yes/no)

1. **Continuation entries need an established bias.** That makes bias a gate for the continuation model only. Early and confirmed entries stay bias-agnostic, with bias as score points.
2. **"Developing" (intrabar) signals vs your rule "signals only on confirmed bars".** Proposal: show developing setups in the dashboard only, with no chart marker and no alert. Markers and alerts stay close-only, so history never changes.
3. **"CVD when available."** Without footprint (your decision) CVD is the estimated bar-delta CVD, labelled "est. CVD". Real CVD can plug into the existing `barDelta()` hook later.

## 4. Upgrade plan (for approval)

**Liquidity**
- Fast local pools: 1M pivots L=2 as "local", besides L=5.
- Overnight high/low pool (18:00–09:30).
- Keep PDH/PDL, OR, Asia, London, prior NY and EQH/EQL.
- A broken level is kept as "broken" so a second sweep is still detected.

**Sweep quality score** (replaces the binary gates). A sweep is graded strong / acceptable / weak from:
- penetration vs a session-aware ATR (max of the 14-bar ATR and the median range of the same minute over past sessions, so the open is not "too deep");
- rejection over the sweep bar plus the next bar;
- reclaim speed (1–3 bars best, 4–10 still allowed at a lower grade);
- follow-through after the reclaim.

RVOL adds points; it no longer vetoes.

**Three independent models.** Each has a few mandatory items, and the rest is weighted.

- **EARLY**
  - Mandatory: a sweep (any grade except weak) AND reclaim AND an early reversal trigger within 5 bars of the extreme. The trigger is a close beyond the prior bar's high/low (micro break) on a bar with body ≥ 0.6×ATR, or a rejection bar with a ≥ 50% wick.
  - Stop beyond the sweep extreme plus a buffer.
  - Grade B by default. A or A+ only with strong confluence (VWAP reclaim, 5M agreement, est. CVD divergence, strong sweep).
- **CONFIRMED**
  - Mandatory: sweep, then MSS. Displacement becomes points, not part of the MSS. The MSS level is the nearest swing (L=2), or the micro-structure (L=1) formed after the sweep's last push.
  - Entry: a retest of the FVG, IFVG or MSS level (break-and-retest). Or, if there is no gap and the MSS bar itself is strong, at the MSS bar's close.
  - Stop at the sweep extreme, or under the MSS swing if that gives a valid, tighter R.
- **CONTINUATION**
  - Mandatory: an established bias (5M structure in the direction AND price on the right side of VWAP AND HTF bias not opposite), plus a pullback into VWAP ± band, an FVG/IFVG, or a swept local pool, plus a resumption trigger (a close beyond the pullback's micro high/low).
  - Stop beyond the pullback extreme.
  - One entry per pullback, and no fresh sweep needed.

**Weighted confluence score (0–100), then A+ / A / B.** Factors:
- sweep grade and pool type;
- MSS, displacement, FVG/IFVG;
- VWAP position and reclaim;
- 5M structure, HTF bias;
- est. CVD agreement or divergence, RVOL;
- regime (trend/range) fit;
- room to the next opposing pool.

A missing optional item lowers the score; it does not block the trade. B is shown as "early/developing, more risk".

**Risk**
- Structural stop.
- TP1 = 1.5R, or the nearest pool if it is ≥ 1.5R.
- TP2 = the next pool ≥ 2R (else 2R).
- **No signal if the nearest opposing pool is < 1.5R away, or if no logical stop exists.**
- The R cap uses the session-aware ATR.

**Repainting**
- All markers and alerts stay at bar close.
- A "developing" row is calculated on the live bar, dashboard only, labelled "intrabar, not a signal".

**Dashboard.** Shows bias, regime, VWAP, liquidity, MSS, FVG and readiness per side, plus the exact missing item ("short: sweep ✓, MSS ✗ needs close < 21 412.25, EARLY available: no — no reversal bar yet; CONTINUATION available: yes at VWAP 21 398").

**Strategy**
- A **legacy switch** runs the old logic on the same data, for old vs new comparison.
- Stats per model (early / confirmed / continuation) and per grade: win rate, avg R, expectancy, max DD, signals per session.
- The commission and slippage already in the build stay. You can raise slippage to 2 ticks for the open.

## 5. Honest limits

- **I cannot compile Pine here, and I cannot reach TradingView or MNQ market data from this environment.** I can check the code by hand and with scripts, but the compile happens in your Pine Editor. Send any error and I'll fix it.
- **I cannot claim an improvement before it is tested.** Your Essential plan loads about 10k 1m bars, roughly 7 sessions. That is enough to see if signals appear and what they look like. It is **not** enough to test trending, ranging and volatile regimes separately, or to avoid fitting one period.

## 6. How the validation will be done

1. **TradingView (you).**
   - Run the strategy twice on the same chart: legacy on, then legacy off.
   - The stats table shows signals per session, win rate, avg R, expectancy and max DD per model, with commission $0.62/side and 1–2 ticks slippage.
   - Send me screenshots of both tables.
2. **Offline, for a real sample (needs data).**
   - With months of MNQ 1m OHLCV as CSV, I can build a Python replica of both versions and test by regime: trend / range / high-volatility days.
   - It runs walk-forward, so it is not fitted to one period, and it separates early / confirmed / continuation.
   - Sources: TradingView "Export chart data" each week (adds up over time), or a paid 1m history file.

Without step 2, any "improvement" claim would be a guess. I will label it that way.
