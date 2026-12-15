# Phase 8 — Final audit

Scope: `pine/MNQCore.pine` (library), `pine/MNQ_Engine.pine` (indicator),
`pine/MNQ_Strategy.pine` (strategy), and the generated one-paste files
`pine/MNQ_Engine_SingleFile.pine` / `pine/MNQ_Strategy_SingleFile.pine`.

No Pine compiler is available outside TradingView, so this audit is a static
review plus scripted checks. The only real proof is a clean compile in the
Pine Editor. If you see a red error there, send the exact text and line number.

## 1. Hard rules

| Rule | Status | Where / how |
|---|---|---|
| Pine v6 | ✅ | `//@version=6` in every file |
| 1m MNQ only, error elsewhere | ✅ (signals) | `runtime.error` on seconds/tick charts, on any non-MNQ symbol (testing override input), and on any chart other than 1m when view-only mode is off. Above 1m the indicator shows bias + levels only (section 6): sweeps, setups, signals and alerts run only on 1m. The strategy is always 1m-only. |
| HTF only via `request.security(sym, tf, expr[1], lookahead_on)` | ✅ | `htfEngine`, `swingFeed`, `prevBarRange` return every element `[1]`-offset. All requests use `lookahead_on`, none use `lookahead_off`. Self-check counts any HTF value seen before that bar's close time (should stay 0). |
| Signals / alerts on confirmed bars only | ✅ | All engines run inside `if barstate.isconfirmed`. Every `alert()` uses `alert.freq_once_per_bar_close`. |
| One entry per FVG | ✅ | A setup arms one FVG (stage 2) → signal (stage 3) or rejection (−1). A resolved setup is never re-armed. Catch-up replay can never enter. |
| Alerts carry a setup ID | ✅ | `id=LONG-yyMMdd-HHmm-<pool>` / `SHORT-…`. Sweep alerts carry `BULL-…` / `BEAR-…`. |
| No footprint | ✅ | No `request.footprint` and no `request.security_lower_tf`. Flow is Tier C (bar estimate). `barDelta()` is the single swap point for a future footprint module. |
| Estimated volume never called real delta | ✅ | Tooltips, dashboard, alerts and reasons all say "estimated" / "not real bid/ask delta" |
| Score never called a win probability | ✅ | Input label, dashboard and alert all say "priors, not a probability" |
| Every threshold is an input | ✅ | Starting values as specified (sweep, flow, execution, risk, score) |
| HTF bias is information only | ✅ | Tagged With-trend / Neutral / Countertrend. Alignment points are added only when with-trend. The strategy reports all three groups separately. |
| Explain valid / rejected | ✅ | Every sweep, setup and rejection carries a ✓/✗ reason (tooltip + dashboard) |

## 2. Static checks run

| Check | Result |
|---|---|
| Bracket / parenthesis balance, 4-space indentation, no tabs (all 4 sources) | clean |
| `for i = 0 to size − 1` on an empty array (Pine would run i = 0 and i = −1 → "index out of bounds") | every loop guarded by `size() > 0` / `back >= 1` |
| v6 int ÷ int returns float, assigned to an `int` | none (`int(...)` / `math.floor` wrappers present) |
| `bool` set to `na` (illegal in v6) | none |
| Exported library functions: typed params, no global variables | clean |
| Single-file builds: no `core.`, `export` or `import` left | asserted by `tools/build_single.py` |
| Request budget | 6 of 40 (240, 60, 30, 5, D, W) |
| Name clashes, library vs indicator | none |

## 3. Known limitations (honest list)

- **Essential plan: about 10k bars of 1m history, roughly 7 sessions.**
  - RVOL needs 5 sessions before it is used (n/a until then, and it does not block).
  - The time-of-day impact baseline is thin.
  - The backtest will hold very few trades. Under 30 trades the table says **NOT significant**, and it means it.
- **Tier C flow is an estimate.** A close near the high is counted as buying even when it was not. It is a weak filter: you can turn it off with "Require flow check" and compare the two runs in the strategy (ablation).
- **Strategy fills.**
  - Entry is market at the next bar's open (E3), with 1 tick slippage and $0.62 per side commission.
  - If a TP and the stop fall inside the same 1m bar, TradingView's bar-magnifier rules decide the order. Essential has no bar magnifier, so treat close calls as uncertain.
- **The score is a fixed prior,** not fitted to data. Do not tune it on the same ~7 sessions you test on.
- **`last_bar_time`** is used only to split the backtest into halves for the report. It never touches a signal.

## 4. Troubleshooting ("it does not work")

| What you see | Cause | Fix |
|---|---|---|
| Red `!` with "needs a 1-minute chart" | Chart is on seconds/ticks, or view-only mode is off (always the case in the **strategy**) | Choose **1m** |
| Orange "VIEW ONLY" dashboard, no signals | Chart is above 1m: view-only mode (section 6) | Normal. Switch to **1m** for sweeps, setups and signals |
| Red `!` with "needs MNQ1!" | Another symbol | Search **MNQ1!** (CME) |
| Script titled "Library preview" with a flat line | The **library** (MNQCore) was added to the chart | Remove it. Add **MNQ Engine** or **MNQ Strategy** instead. |
| Error mentioning `YOUR_USERNAME/MNQCore` or "Could not find library" | The import version of the indicator was pasted | Use the **SingleFile** versions (copy page buttons). They need no library. |
| Compiles, but no signals | Working as designed: few, strict setups. It also needs warm-up: liquidity pools need the prior day/week, RVOL needs 5 sessions. | Scroll back. Check the dashboard "why" rows. For a test only, set **Min score** to 0 and turn off **Require flow check**. |
| Strategy table shows 0 trades | Same as above, plus only ~7 sessions on Essential | As above. Do not draw conclusions from < 30 trades. |
| Any other red compile error | Unknown until seen | Send the exact message and line number (screenshot is fine) |
| Can't find the Pine Editor on the phone | TradingView does not offer it in the phone app | Paste once from a computer or tablet. After saving, the script is under Indicators → **Personal** on the phone. |

## 6. View-only mode (charts above 1m)

Setting: **Chart guard → Above 1m: view-only mode** (on by default in the indicator, always off in the strategy).

**Shown on a higher chart**
- The HTF bias, from the same library engine and the same `expr[1]` + `lookahead_on` requests.
- The liquidity levels: PDH/PDL, PWH/PWL, Asia, London, prior NY and the opening range.
- The same no-lookahead and intrabar self-checks.

**Not shown:** sweeps, setups, the order-flow estimate, RVOL, signals and alerts. Their rules are written in 1m bars ("reclaim within 3 bars", "FVG expires after 60 bars", RVOL by minute of day). On a 15m chart those numbers would mean something else, so they are switched off, not rescaled.

**Honesty rules**
- **A higher timeframe below the chart timeframe is never shown.**
  - Its bias is left out (n/a), and the remaining weights are re-normalised.
  - It is requested on the chart's own timeframe and then masked, so no lower-timeframe data is evaluated.
  - Alignment is judged over the higher timeframes that remain. One timeframe alone is never "Strong".
- **A session level is built only when the chart's bars open exactly on the session's start and end.** CME bars are aligned to the 18:00 New York open. Otherwise the level is listed as n/a; it is never estimated.
- **Premium/discount uses the lowest higher timeframe the chart can show:** 30M on charts up to 30m, then 1H, then 4H.
- **A level is removed once a closed chart bar trades through it** by more than the min penetration. It is not classified: there is no valid/failed label off 1m.

What each chart timeframe can show:

| Chart | HTF bias from | Levels built |
|---|---|---|
| 1m | 4H · 1H · 30M | all, plus 1M/5M swings, EQH/EQL, sweeps, signals |
| 2m | 4H · 1H · 30M | all except OR |
| 3m, 5m, 15m | 4H · 1H · 30M | all |
| 30m | 4H · 1H · 30M | all except OR |
| 45m | 4H · 1H | PDH/PDL, PWH/PWL |
| 1H | 4H · 1H | Asia, London, PDH/PDL, PWH/PWL |
| 2H | 4H | Asia, London, PDH/PDL, PWH/PWL |
| 3H | 4H | PDH/PDL, PWH/PWL |
| 4H | 4H | Asia, PDH/PDL, PWH/PWL |
| 1D | none (n/a above 4H) | PDH/PDL, PWH/PWL |

**Optimisation**
- The 1m path is unchanged. On a 1m chart all three higher timeframes are available, so the same `combinedBias` call is used.
- Above 1m, the large 1m-only buffers are never allocated: the RVOL ring (1440 × sessions) and the impact baseline.
- The sweep, setup and flow state machines are skipped entirely.

## 7. Next work (optional)

- A footprint module can be added later behind `barDelta()` if a higher plan adds it.
- Validation needs more trades than Essential can provide:
  - Export the strategy's List of Trades (CSV).
  - Run it offline: walk-forward, deflated Sharpe, probability of backtest overfitting.
