# MNQ Map v6: 1M · 5M · 15M · 1H as separate layers (FVG · IFVG · CISD first)

**Analysis only.** It never says buy or sell. It makes no entries, stops or targets, sends no alerts and predicts nothing. The decisions are yours.

It is **not compiled on TradingView yet**. Every static check I can run here passes (see section 6). Test it on Paper Trading first.

Files:
- `pine/MNQ_Engine_SingleFile.pine`: paste this one (library built in, any plan).
- `pine/MNQCore.pine`: the library, version 8 (unchanged since v5).
- `pine/MNQ_Engine.pine`: the same indicator, importing the library.
- `pine/archive/MNQ_Map_v5_SingleFile.pine`: v5 as it was. `pine/archive/*_v4_*`, `*_v3_*`, `*_v1_*`: older versions.

---

## 1. What was wrong with v5 (inspection before the change)

| Problem in v5 | Why it mattered | v6 |
|---|---|---|
| **Timeframes mixed on one map.** Liquidity of every timeframe and session sat in one shared pool list; EQH / EQL could merge a 1M swing with a 5M one; a 1M sweep was labelled with the pools of other timeframes ("PDH + 15M SH"); confluence boxes joined zones of 4H + 15M + liquidity into one box | You could not tell which timeframe a line belonged to | Each layer has its **own** liquidity list, zones, CISD and structure. Equal highs / lows merge only swings of the same layer. Confluence boxes removed |
| Too many things on screen: 6 timeframes, zones, S/D, confluence, sweeps, markers, dealing range, developing boxes, 14 session levels | "I don't understand anything on my chart" | 4 layers, FVG / IFVG / CISD first; OB, MSS / BOS, extra session levels off by default |
| Category colours (blue FVG, purple IFVG, orange OB, teal S/D) did not show direction | Direction had to be read from small arrows | Colour = direction: teal bullish, coral bearish. IFVG has its own amber, dashed border |
| Zone lifecycle judged on 1m closes for every timeframe | A 1H FVG could flip to IFVG on one 1m close | A zone flips / dies only on a **close of its own timeframe** |
| Swing liquidity: one swing per HTF and side | An older untaken 1H high vanished when a new one formed | Up to 8 active levels per layer and side, nearest `liqN` drawn |
| Sweeps drawn with grade (✓ / ~) and RVOL | Extra noise; the grade is a prior, not a fact | Simpler: a level is **swept** (traded through, closed back inside within N bars) or **broken** (accepted beyond), then faded |

Removed, and why:
- **4H, 30M**: you trade 1M / 5M / 15M / 1H. 4H trend score (htfEngine) and the 30M dealing range went with them.
- **Supply / demand bases**: not in your method; OB covers the idea.
- **Confluence boxes**: they merged timeframes, which is what you asked not to do, and "forced" confluence.
- **Graded sweep labels, RVOL, session ATR, sweep → MSS links, 1M reaction labels**: they combined layers. Swept / broken status stays per level.
- **Developing session boxes**: still there, off by default ("Ranges while they build").

## 2. Architecture

```
Layers   0 = 1H · 1 = 15M · 2 = 5M · 3 = 1M (or the chart's own timeframe, e.g. 3M / 4H)
Data     request.security(…, mapFeed(…)[1], lookahead_on) for 1H / 15M / 5M = last CLOSED bar only
         When the chart IS that timeframe, the layer is computed on the chart (no request, no delay)
         A layer below the chart timeframe is switched off (it cannot be built from bigger bars)
         D / W prevBarRange → PDH / PDL / PDC / PWH / PWL           5 requests in total
Engine   barstate.isconfirmed only
         per layer k:  new swing high → BSL of k (EQH if within tolerance of a BSL of k)
                       new swing low  → SSL of k (EQL …)
                       new FVG / OB slot → zone of k
                       new CISD → "k CISD ▲/▼" label + dashed line at its level
                       new MSS / BOS (optional) → "k MSS ▲/▼"
         liquidity:    active → swept / broken (chart bars) → faded → deleted after N bars
         zones:        tapped (chart bars) · FVG → IFVG on a close of ITS timeframe beyond the far edge
                       · IFVG / OB removed on a close of its timeframe through it · expiry by age
Drawing  last bar only, everything redrawn (nothing accumulates):
         per layer: nearest maxFvg FVGs, maxIfvg IFVGs, maxOb OBs per side, liqN BSL + liqN SSL
         session / day levels (grey, own label column) · legend · dashboard
```

Mode **Show**:
- *Selected timeframes* (default): the layers you tick, together. On a 1m chart all four; on a 5m chart 5M / 15M / 1H; on a 15m chart 15M / 1H.
- *Chart timeframe only*: only the layer of the chart you are on. Click 5m, you see only 5M; click 1m, only 1M.

How you tell layers apart: every label starts with its timeframe (`5M BSL`, `15M FVG ▲`, `1M CISD ▼`), and liquidity lines have a style per layer: **1H thick solid · 15M solid · 5M dashed · 1M dotted**, higher layers less transparent. Liquidity labels of different layers sit in separate columns right of price, so they never stack. A level that exists on a higher layer at the same price is drawn once, on the higher layer.

## 3. Detection logic

All thresholds are inputs. ATR = ATR(14) of that layer's timeframe. Every value comes from closed candles of that timeframe.

**Swing / BSL / SSL.** Swing high = `ta.pivothigh(high, N, N)` on the layer (N = 5 on 1M, 3 on 5M / 15M / 1H). BSL = resting above a swing high, SSL = below a swing low. A new swing within `eqTicks` ticks or `eqAtr × ATR` of an active level of the same layer and side makes it EQH / EQL ×n. State: *active* → price trades through → *swept* if a chart bar closes back inside within `sweepBars` bars, else *broken*. Both stop extending and fade; they disappear after `keepSwept` bars.

**FVG.** Three closed candles; the middle one has body ≥ `dispAtr × ATR` and ≥ 50 % of its range. Bullish: low of candle 3 > high of candle 1 by ≥ `fvgAtr × ATR`. Bearish mirrored. The box spans the gap and appears after candle 3 has closed.

**IFVG.** A FVG whose own timeframe closes beyond its far edge (bullish FVG: close below its bottom). It becomes an IFVG of the opposite direction, starts from the inversion time, has an amber fill and a dashed border. A later close of that timeframe back through it removes it. Touches are shown as "retested".

**Quality points (FVG / IFVG).** Displacement ≥ 1.5× / 2.2× the threshold +1 / +2 · body ≥ 75 % of range +1 · gap ≥ 2× the minimum +1 · the move took a swing first +1 · its timeframe broke structure the same way within 4 bars +1 · untouched +1 (−1 once price traded past the middle) · 1H +1. Medium ≥ 3, high ≥ 5. This ranks how cleanly a gap formed. It is not a probability.

**CISD.** Bullish: there is a run of ≥ `cisdRun` bearish candles whose low is the `cisdLook`-bar low, and a candle of that timeframe closes above the **open of the first candle of that run**. Bearish mirrored. The label sits at that open, with a short dashed line at the level.

**Order block.** The last opposite candle before a displacement move that left an FVG; structure must break the same way within 3 bars. Removed when its timeframe closes through it. Very faint fill, off by default.

**MSS / BOS** (off by default). A close of that timeframe beyond the last confirmed swing. MSS = against the current direction, BOS = with it. On 1M an MSS also needs displacement ≥ `mkDisp × ATR`.

**Session levels.** Asia, London, overnight, NY opening range (default 09:30–09:45 New York), PDH / PDL / PDC, PWH / PWL. They are not a timeframe layer, so they are drawn in neutral grey with their own label column, and they are "taken" once price trades through.

## 4. Dashboard and legend

Bottom left, Full / Collapsed / Off:

| Row | Shows |
|---|---|
| SESSION | Current session and time |
| 1H / 15M / 5M / 1M | Per layer: structure (Bullish / Bearish), last CISD with time, number of active FVG / IFVG (and OB if on) |
| BSL ▲ / SSL ▼ | Nearest active level above / below on the layers shown, with its layer and distance |
| OR | Building / set, price above / inside / below |

Collapsed keeps SESSION, BSL and SSL. The legend (top right) explains colours and line styles.

## 5. Limitations and repainting risks

- **No repaint on closed bars.** HTF values are the last *closed* bar (`expr[1]` + `lookahead_on`). This is the documented non-repainting pattern. `lookahead_off` without `[1]` would repaint the live HTF bar on realtime data, so it is not used. Decisions run on confirmed chart bars only.
- **Delays** (the price of not repainting): a swing is known N bars of its timeframe after it (1M 5 min, 5M 15 min, 15M 45 min, 1H 3 h). An HTF FVG / CISD appears on the first chart bar after that HTF candle closed.
- **Alignment across chart timeframes**: an HTF label sits at the open time of the HTF candle that produced it, on every chart. On a chart equal to the layer's timeframe the layer is computed directly, so it is the same as on 1m, only one HTF bar sooner.
- **Newest slot per bar**: each layer reports its newest FVG / OB per side and bar, so two FVGs completed on the same bar cannot both be captured (rare). Zones and swings before the chart's first bar are unknown.
- **Touches** (tapped / retested, swept / broken) are judged on chart bars, which is what you see. FVG → IFVG and removal are judged only on closes of the zone's own timeframe.
- **Session levels** need chart bars that start and end on the window (always true on 1m).
- **No order flow, no footprint.** Nothing estimates delta or absorption from OHLCV.
- **No backtest**: there are no entries to test. Points are priors.
- **Drawing limits**: at most 4 × (10 + 10 + 6 + 6) zone boxes and 200 CISD / structure marks; everything else is redrawn on the last bar. Well inside 500 lines / 500 labels / 200 boxes.

## 6. Checks run here (no TradingView compiler available)

| Check | Result |
|---|---|
| Bracket / quote / indentation lint | 0 issues |
| Undefined names | none (only hex colours flagged, as expected) |
| Duplicate declarations (global, local) | 0 |
| Use before declaration | 0 |
| Scopes | 149 of 550 |
| Compiled tokens (model calibrated on v3.5 = 104,312) | about 31,000 of 100,256 |
| `request.*` calls | 5 of 40 |
| "buy", "sell", "long", "short", "entry" in labels | none, except "buy-side / sell-side liquidity"; no alert() |

## 7. First test on Paper Trading

1. Paste `pine/MNQ_Engine_SingleFile.pine` into a new Pine Editor script, save it, add it to 1m MNQ1!. Remove v5 from the chart.
2. Click 5m, 15m, 1h: with *Selected timeframes* the 5M / 15M / 1H drawings stay in the same place; with *Chart timeframe only* each chart shows only its own layer.
3. Check one 5M FVG by hand on a 5m chart: three candles, the gap, and the box appears only after the third candle closed.
4. Check a CISD: find the run of opposite candles and its first open; the label must sit at that open, on the candle that closed beyond it.
5. Scroll back: drawings of closed bars must not move.
6. Too busy? Switch off 1M or 1H, set "Lines per timeframe" to 1, or quality to "High only".
