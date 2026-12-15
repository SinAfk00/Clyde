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
| 1m MNQ only, error elsewhere | ✅ | `runtime.error` if `timeframe.period != "1"` or `syminfo.root != "MNQ"` (testing override input) |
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
| Red `!` with "needs a 1-minute chart" | Chart is not on 1m (the phone app often opens on 5m or 1D) | Tap the timeframe and choose **1m** |
| Red `!` with "needs MNQ1!" | Another symbol | Search **MNQ1!** (CME) |
| Script titled "Library preview" with a flat line | The **library** (MNQCore) was added to the chart | Remove it. Add **MNQ Engine** or **MNQ Strategy** instead. |
| Error mentioning `YOUR_USERNAME/MNQCore` or "Could not find library" | The import version of the indicator was pasted | Use the **SingleFile** versions (copy page buttons). They need no library. |
| Compiles, but no signals | Working as designed: few, strict setups. It also needs warm-up: liquidity pools need the prior day/week, RVOL needs 5 sessions. | Scroll back. Check the dashboard "why" rows. For a test only, set **Min score** to 0 and turn off **Require flow check**. |
| Strategy table shows 0 trades | Same as above, plus only ~7 sessions on Essential | As above. Do not draw conclusions from < 30 trades. |
| Any other red compile error | Unknown until seen | Send the exact message and line number (screenshot is fine) |
| Can't find the Pine Editor on the phone | TradingView does not offer it in the phone app | Paste once from a computer or tablet. After saving, the script is under Indicators → **Personal** on the phone. |

## 5. Next work (optional)

- A footprint module can be added later behind `barDelta()` if a higher plan adds it.
- Validation needs more trades than Essential can provide:
  - Export the strategy's List of Trades (CSV).
  - Run it offline: walk-forward, deflated Sharpe, probability of backtest overfitting.
