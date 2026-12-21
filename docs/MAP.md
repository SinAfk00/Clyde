# MNQ Map v5: multi-session market structure & level mapping

**Analysis only.** v5 maps structure, liquidity, zones and session levels across 4H, 1H, 30M, 15M, 5M and 1M. It never says buy or sell. It makes no entries, stops or targets, sends no trade alerts and predicts nothing. The decisions are yours.

It is **not compiled on TradingView yet**. Every static check I can run here passes (see the end of this file). Test it on Paper Trading first.

Files:
- `pine/MNQ_Engine_SingleFile.pine`: paste this one (library built in, any plan).
- `pine/MNQCore.pine`: the library, version 8.
- `pine/MNQ_Engine.pine`: the same indicator, importing the library.
- `pine/archive/MNQ_Engine_v4_SingleFile.pine` and `pine/archive/MNQ_Strategy_v4_SingleFile.pine`: v4 as it was, kept so you can go back.
- `pine/archive/*_v3_*`, `*_v1_*`: older versions, unchanged.

---

## 1. What the old script was (inspection before the change)

v4 had three layers:

| Layer | What it did | v5 |
|---|---|---|
| HTF bias (`htfEngine`, 30M / 15M) | Structure + EMA trend score per timeframe | **kept**, now on 4H and 1H (dashboard context) |
| Zone feed (`zoneFeed`, 15M / 5M) | FVG, IFVG, OB, MSS / BOS with displacement, newest of each | **replaced** by `mapFeed` (more timeframes, S/D, CISD, formation points); lifecycle moved into the chart (all zones, not only the newest) |
| Liquidity engine | Pools (1M / 5M swings, EQH / EQL, Asia, London, NY, OR, ON, PDH / PDL, PWH / PWL), sweep state machine, RVOL, session ATR | **kept**, the core of the map. Added 15M / 1H / 4H swing liquidity |
| V4 chain | sweep → 5M MSS → 5M zone → return → 1M CISD, score, entry, stop, targets, alerts | **removed** (you asked for a map, not signals). The 5M link "sweep → MSS" stays as a drawn connection only |
| ES intermarket | Score factor for entries | **removed** (it only fed the entry score) |
| Strategy build | Backtest of the entries | **removed** (no entries to test). Archived |
| Dashboard | BIAS · STRUCT · LIQ · ZONE · CISD · ES · SETUP · STATUS · TRADE | **replaced** by the 8-line map panel |

Nothing that worked was swapped out silently: each removal is in the table, and v4 stays in `pine/archive/`.

## 2. Architecture (v5)

```
request.security (9 calls, all expr[1] + lookahead_on = last CLOSED bar)
  htfEngine  4H, 1H            → bias class for the 4H / 1H rows
  mapFeed    4H, 1H, 30M, 15M, 5M → structure, swings, FVG / OB / S/D slots, CISD
  prevBarRange D, W            → PDH / PDL / PDC, PWH / PWL
chart (1m) direct call
  mapFeed(…, off = 0) on 1M    → 1M structure, CISD, 1M swings (1M zones optional)

Confirmed-bar engine (barstate.isconfirmed only)
  sessions  → Asia / London / NY / OR / ON ranges → pools + named levels
  pools     → penetrations → sweep state machine → graded sweep labels
  zone store→ lifecycle (mitigate / flip / invalidate / confirm / expire), then capture new slots
  markers   → MSS / BOS per timeframe, CISD 15M (5M optional), sweep → 5M MSS link, 1M CISD reaction

Last bar only (redrawn, nothing accumulates)
  zones (nearest N passing the grade) · confluence (gold) · named levels · other liquidity
  30M dealing range · developing Asia / London / OR boxes · dashboard
```

## 3. Change log

Library `MNQCore` (version 7 → 8):
- **New** `mapFeed(swLen, dispAtr, fvgAtr, cisdRun, cisdLook, off)`, 41 values per timeframe, and `type MapF`.
- **New** private `mSide`: newest bullish / bearish FVG, order block and supply / demand base, each with formation points.
- **New** pool kinds 11 = 15M swing, 12 = 1H swing, 13 = 4H swing (names `15M SH/SL`, `1H SH/SL`, `4H SH/SL`; rank between EQ and OR, between London and prior NY, between PDH/PDL and PWH/PWL).
- `prevBarRange()` now also returns the close (PDC).
- `sweepGrade()` takes plain thresholds instead of `V2Params`.
- **Removed**: the v1 setup and execution code, the v2 entry engine (EARLY / CONFIRMED / CONTINUATION / ORB, scores, grades, signal tracking), the V4 chain and score, `zoneFeed` / `HtfZones` / `zoneHit`, the estimated order-flow module (bar-range delta), potential absorption, and the ES feed `imFeed`. None of it feeds a map, and the order-flow estimate was exactly what you asked not to invent from OHLCV.

Indicator:
- **Removed**: the entry engine, entry and DEVELOPING alerts, stop / target / size inputs, trade management, the ES factor, the v4 score, the strategy build and appendix, the "view-only" switch (the map works on any minute chart: the 1M layer and any layer below the chart switch off).
- **New**: zone store across six timeframes, quality grade, confluence, MSS / BOS markers per timeframe, CISD labels, sweep → 5M MSS links, 1M CISD reactions, named session levels with taken status, developing session boxes, 30M dealing range, session timezone input, new dashboard (Full / Collapsed / Off).
- **Kept as they were**: the pool engine, equal highs / lows, the sweep state machine and grade, RVOL, session ATR, session windows and OR window inputs, "My clock".

## 4. Detection logic

All thresholds are inputs. "ATR" is ATR(14) of the timeframe in question.

**Swings.** Pivot high / low with N bars each side (HTF default 3, 1M default 5). A swing exists only once N bars of its timeframe have closed after it.

**MSS / BOS.** A close beyond the last confirmed, not yet broken swing. Against the current structure state = MSS (market structure shift), with it = BOS. Each swing can be broken once. Displacement of a break = the strongest body among the break bar and the 2 bars before it, in ATR. Markers: a dotted line from the broken swing to the break bar. By default only MSS, on 4H / 1H / 15M / 5M, and 1M only with displacement ≥ 1×ATR. Two timeframes breaking the same level at the same time share one label (`15M·5M MSS↑`).

**Displacement candle.** Body ≥ 1.0 × ATR of the bar before and ≥ 50% of its own range.

**FVG.** Three bars where bar 2 is a displacement candle and the gap (low of bar 3 above high of bar 1, or the mirror) is ≥ 0.3 × ATR.

**IFVG.** When a bar of the FVG's own timeframe closes beyond the far edge, the FVG flips into an IFVG of the other polarity (same price range, drawn from the flip). An IFVG closed through again is invalidated.

**Order block.** The last opposite candle before the displacement leg, kept only if that leg also broke structure within 3 bars. A close of its timeframe beyond the far edge invalidates it.

**Supply / demand.** The 2-candle base before the leg: demand = highest body top to lowest low, supply = highest high to lowest body bottom. Same promotion rule as the order block. A base that overlaps an order block of the same timeframe and side is shown as one zone, `OB+S/D`.

**CISD.** A close beyond the open of the first candle of the latest run of opposite candles (≥ 2 candles), when that run made the 10-bar low (bullish CISD) or high (bearish). 15M CISD labels are on by default, 5M is optional. A 1M CISD inside a valid 5M-or-higher zone of the same side is labelled `1M CISD↑ in 15M FVG` ("reaction"). It is a fact about delivery, not an entry.

**Liquidity.**
- Pools are BSL above price (highs) and SSL below (lows): 1M / 5M swings, equal highs / lows (swings within max(2 ticks, 0.1×ATR) merge), Asia, London, NY, OR, ON, PDH / PDL, PWH / PWL, and the last 15M / 1H / 4H swing.
- A pool traded through is removed (its liquidity is taken).
- **Sweep** (1m chart): a penetration of at least max(1 tick, 0.05×ATR), then one of these outcomes:
  - Valid: a close back inside within 3 bars, depth ≤ 1.75 × session ATR, and a rejection (wick ≥ 40% or a close in the favourable half) with RVOL ≥ 1.
  - Failed breakout: the close back inside comes later.
  - Breakout: no reclaim within 10 bars.
- Graded strong / acceptable, by depth, reclaim speed and rejection. Only graded sweeps are labelled.
- **Sweep → 5M MSS link**: a 5M break in the sweep's direction within 60 1m bars, whose leg starts within 0.5 × 5M ATR of the swept extreme.

**Quality grade (points).**

| Item | Points |
|---|---|
| Displacement ≥ 1.5× / 2.2× the threshold | +1 / +2 |
| Displacement body ≥ 75% of its range | +1 |
| Gap ≥ 2× the minimum FVG size | +1 |
| The leg took a swing within the 4 bars before it (liquidity context) | +1 |
| OB / S/D promoted by an MSS (not a BOS) | +1 |
| Structure confirmed: OB / S/D always; FVG / IFVG if its timeframe breaks structure the same way within 4 bars | +1 |
| Fresh (not touched yet) / traded past its midpoint | +1 / −1 |
| 4H or 1H zone (swing significance) | +1 |
| Inside a valid higher-timeframe zone of the same side (HTF confluence) | +1 |

HIGH ≥ 6, MEDIUM ≥ 4, else LOW. HIGH and MEDIUM are shown, LOW only if you switch it on. The points are priors: they rank zones by how they formed. They are **not** a probability, and they were not fitted to any data.

**Zone states on the chart.**

| State | Drawing |
|---|---|
| Fresh | Solid border |
| Mitigated (touched since it formed) | Dashed border, fainter |
| Invalidated | Grey, dotted, ✗, removed after 60 bars |
| Expired | Removed after 60 bars of its timeframe; per timeframe at most 6 zones are kept, the oldest go first |

The nearest 14 zones to price are drawn. The text in the box reads `timeframe kind direction · grade`, plus `· Asia` when the zone formed during the Asia window (15M and lower).

**Confluence (gold).** Drawn zones of different timeframes on the same side that overlap: the gold box is their common price range. A zone can also pair with a significant level within 0.25 × the zone's ATR (an untaken session or day level, EQH / EQL, or 15M / 1H / 4H swing liquidity). The text lists every contributor and the price range, for example `◆ 1H OB + 15M FVG + PDL ↑ · 21450.25–21462.00`. It shows where things line up, nothing more.

**Sessions** (timezone input, default New York; DST handled by TradingView):
- Asia, London and the OR show a dashed **developing** box during their window.
- At the window's end the high and low are **frozen** as levels (Asia H / L, London H / L, ORH / ORL / OR mid), extended right, and the levels become liquidity pools.
- ON H / L comes from 18:00–09:30. PDH / PDL / PDC and PWH / PWL come from the previous closed D / W bar.
- A level traded through is kept, faded, with "·taken". With "Sessions of levels kept" above 1, earlier sessions stay faded without a label.
- Labels closer than 0.5 × 1m ATR join into one label, so they do not overlap.

**Dashboard** (bottom left; Full, Collapsed or Off):

| Row | Shows |
|---|---|
| SESSION | Current session and time |
| 4H | Bias class, last MSS / BOS, premium / discount in the 4H swing range |
| 1H | Structure state, last break, location |
| 15M | The 15M zone price is in, or the nearest above and below |
| 5M | Structure, last break, displacement, last CISD |
| LIQ ↑ / LIQ ↓ | Nearest significant liquidity with its distance |
| OR | Forming / frozen, mid, price above / inside / below |

Collapsed keeps SESSION and LIQ ↑ / ↓. Tooltips give the details (for example every active 15M zone with its points and status).

## 5. Limitations and repainting risks

- **No repaint on closed bars.** HTF values are the last closed bar of that timeframe (`expr[1]` + `lookahead_on`), so history never changes. The engine runs on confirmed 1m bars only.
- **Delays you should know about** (they are what makes it non-repainting):
  - A swing appears N bars of its timeframe after the swing bar: 4H with N = 3 is 12 hours, 15M is 45 minutes, 1M with N = 5 is 5 minutes. MSS / BOS can only use confirmed swings.
  - An HTF zone, break or CISD appears on the first 1m bar after that HTF bar has closed, and is processed when that 1m bar closes.
  - A sweep is classified 1–10 bars after the penetration (the reclaim window).
- **Live by design**: the developing Asia / London / OR boxes and the dashboard's OR "FORMING" range include the live bar. They are marked "developing" and are frozen at the window's end.
- **Newest-zone feed**: each timeframe reports its newest FVG / OB / S/D per side per bar, so two FVGs completed on the same HTF bar cannot both be captured (rare). Zones that existed before the chart's first bars are not known.
- **One swing pool per HTF and side**: a newer 15M / 1H / 4H swing replaces the previous one of the same timeframe, even if the older one is still untaken.
- **Session levels** need chart bars that start and end exactly on the window (always true on 1m). On a higher chart a session it cannot build exactly is left out. A session that started before the chart's history is not used.
- **No order flow.** Nothing estimates delta, absorption or footprint from OHLCV. RVOL (volume against the same minute in past sessions) is used only for the sweep class.
- **Points are priors**, not a probability. There is no backtest because there are no entries. If you want to know whether, for example, HIGH 15M FVGs hold more often than MEDIUM ones, that has to be measured separately.
- **Drawing limits**: TradingView keeps at most 500 lines and 500 labels. The oldest sweep labels are dropped automatically on a long history.

## 6. Checks run here (no TradingView compiler available)

| Check | Result |
|---|---|
| Bracket / quote / indentation lint | 0 issues |
| Undefined names | none (only hex colours flagged, as expected) |
| Duplicate declarations (global, local) | 0 |
| Use before declaration | only the 2 known false positives (`minPen`, `maxDepth` as library parameter names) |
| Scopes | 254 of 550 |
| Compiled tokens (model calibrated on v3.5 = 104,312) | about 54,000 of 100,256 (v3.6, which compiled, was about 96,500) |
| `request.*` calls | 9 of 40 |
| Words "buy", "sell", "long", "short", "entry" in labels or alerts | none, except "buy-side / sell-side liquidity" and "not an entry"; no alert() at all |

## 7. First test on Paper Trading

1. Paste `pine/MNQ_Engine_SingleFile.pine` into a new Pine Editor script, save it as MNQ Map v5, add it to 1m MNQ1!. Remove v4 from the chart.
2. Check the levels: PDH / PDL / PDC against the daily chart, the Asia high / low against 18:00–02:00 New York, ORH / ORL against 09:30–09:45 (`tools/or_check.py` does this from a CSV export).
3. Check one 15M FVG by hand on a 15m chart: the three candles, the gap, and that the box appeared only after the third candle closed.
4. Scroll back: drawings of closed bars must not move.
5. If anything is too busy, switch off a timeframe (Timeframes & zones), raise MEDIUM / HIGH, or lower "Max zones drawn".
