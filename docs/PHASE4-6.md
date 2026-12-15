# Phases 4–6: estimated order flow, 1M entries, risk & score

Built for the **TradingView Essential plan on a phone**:
- **Tier C order flow only.** Essential has no seconds data, so there is no 1-second intrabar data.
- **One paste:** `pine/MNQ_Engine_SingleFile.pine`.
- **Compact dashboard** (8 lines) by default.
- **One indicator slot** on the chart.

## Quick start (phone)
1. Open tradingview.com in the phone browser and switch to desktop site. Open a chart → Pine Editor → paste `MNQ_Engine_SingleFile.pine` → Save → Add to chart.
2. In the TradingView app, open a **1-minute MNQ1!** chart → Indicators → Personal → "MNQ Engine · Phase 6 (single file…)".
3. **Alerts:** tap the alert clock → Condition: *MNQ Engine…* → **Any alert() function call** → Create. Each signal then pushes to your phone with its ID, entry, stop, TP1–TP3, size and score.

## What a signal means
A signal is shown at the **close** of the signal bar and is never moved afterwards. All of these are required:
1. A **valid sweep** of a liquidity pool (Phase 3).
2. **Displacement:** body ≥ 1.2·ATR and ≥ 60% of the range, in the setup direction.
3. **MSS:** a close beyond the last 1M swing (L=2), within 20 bars of the sweep extreme, with a displacement candle already seen.
4. An **FVG** in the move:
   - size ≥ max(2 ticks, 0.25·ATR);
   - it may complete up to 2 bars after the MSS;
   - it expires after 60 bars;
   - it dies on a close beyond its far edge.
5. A **retest** of the FVG plus the **entry check**, using estimated flow: retest I ≥ −0.10 (longs) and a positive signal-bar delta (mirrored for shorts).
6. **Risk inside 0.5–3.0 × ATR.**
7. **Score ≥ 50.**

One entry per FVG. Each setup has an ID such as `LONG-261215-0947-PDL`. A newer sweep in the same direction replaces a setup that is still waiting.

**Entry methods**
- **E3 next-bar market (default):** entry ≈ the signal close, filled at the next bar's open.
- **E1:** limit at the FVG edge.
- **E2:** limit at the FVG 50% level.

**Risk**
- **Stop:** beyond the sweep extreme (or the FVG far edge) by max(2 ticks, 0.10·ATR).
- **TP1** = 1R.
- **TP2** = nearest liquidity pool ≥ 2R away, else 2R.
- **TP3** = next session/HTF pool beyond TP2.
- **Size** = floor($ risk ÷ (risk pts × $2)), capped at 5 contracts.

**Score (out of 100)**
- The points are *priors*, not calibrated. **It is not a win probability.**
- Tap a signal label to see the full breakdown and the ✓ checklist.
- HTF alignment adds points only to with-trend setups. Countertrend setups still trigger; they just don't get those points.

**Rejected setups** are listed on the dashboard ("Last reject") with the reason, for example: "No MSS with a displacement candle within 20 bars", "FVG mitigated", or "Risk 22.5 pt = 3.4×ATR is outside 0.5–3.0×ATR".

## Order-flow states (all estimated)
| State | Rule |
|---|---|
| Buyers / Sellers dominant | \|I\| ≥ 0.15 and RVOL ≥ 1 |
| Potential bullish absorption | I ≤ −0.20, est. sell volume ≥ 1.5× baseline, price impact in the bottom 20% for that time of day |
| Potential bearish absorption | mirror |
| Potential exhaustion | price makes a new extreme while the imbalance weakens by ≥ 0.10 versus the approach window |
| Balanced | none of the above |
| Insufficient data | the RVOL baseline is not ready |

Estimated delta = volume × (2·(close − low)/(high − low) − 1). This comes from bar ranges; it is **not** real bid/ask delta.

## Limits to know
- **History:** Essential loads about 10,000 1m bars (about 7 sessions). The RVOL baseline (needs 5 sessions) and the impact baseline (needs 20 samples per 30-minute bucket) take a few sessions to fill. Until then, flow shows "Insufficient data" and absorption cannot trigger.
- **No backtest yet (Phase 7).** Treat signals as a paper-trading watchlist until the strategy version has been validated.

## Choices made where the spec was open (all inputs)
- Setups come from **valid** sweeps only (unconfirmed sweeps can be turned on).
- The MSS swing is the last confirmed 1M pivot (L=2) at each bar. The setup dies if the sweep extreme is taken out before the MSS.
- When several FVGs form in the move, one whose middle candle is a displacement candle is preferred.
- E1/E2: if the limit is touched but the flow check fails, the setup is rejected. E3 keeps waiting for a later bar inside the FVG.
- The impact baseline uses rolling 10-bar windows per 30-minute bucket. Shorter windows (sweep, retest) are compared against it as an approximation.
- On phones the defaults are less cluttered: HTF BOS markers off, 2 pools drawn per side, unconfirmed-sweep labels off.
