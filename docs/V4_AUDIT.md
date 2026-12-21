# v4 audit: multi-timeframe confluence engine

What the indicator does today (v3.6), checked against each section of the v4 request. For each part: what exists, what is weak, and what v4 would do.

## The hard limit that shapes everything

TradingView rejects a script over **100,256 compiled tokens**. v3.6 is at about **96,500**: there is room for roughly 1,000 more source tokens. The v4 request adds a 15M layer, 5M FVG/IFVG/MSS feeds, CISD, order blocks, HTF zone drawing, a new scoring model and a new dashboard: roughly 6,000–8,000 source tokens.

**So v4 cannot be added on top. Space must be freed first.** The heaviest parts that v4 does not ask for:

| Part | Approx. source tokens | In the v4 request? |
|---|---|---|
| News code parsing, news lockout, macro tape (yields, dollar, semis), daily bias | ~3,500 | no |
| Large board (17 rows) | ~3,000 | no: replaced by a 7-line compact dashboard |
| EARLY, CONTINUATION and ORB entry models | ~2,800 | no: v4 describes one entry model |
| ES confirmation | ~1,600 | no (requested in v3.5) |
| 4H and 1H bias feeds | ~300 | no: v4 uses 30M and 15M |

## Section by section

### 1. Multi-timeframe architecture
- **Today:**
  - HTF bias from 4H / 1H / 30M (weighted).
  - 5M structure used only as context (a state: bullish / bearish).
  - Entries detected on 1M only: the MSS, FVG and retest are all 1M.
  - Data is non-repainting (closed HTF bars, `expr[1]` + `lookahead_on`).
- **Weak:**
  - The hierarchy does not match 30M → 15M → 5M → 1M: there is no 15M, and 4H and 1H take part in the bias.
  - The 5M timeframe confirms nothing. A 1M MSS stands in for the "structural confirmation" that v4 wants from 5M.
- **v4:**
  - **30M** bias.
  - **15M** bias plus its FVG / IFVG / order-block zones.
  - **5M** MSS + displacement + FVG/IFVG, read from closed 5M bars.
  - **1M** CISD / execution.
  - Same non-repaint pattern throughout. A setup against 30M + 15M is labelled COUNTERTREND, never shown as a normal candidate.

### 2. Market structure & bias
- **Today:**
  - HTF engine: swing pivots, BOS / CHoCH, EMA trend, displacement recorded on the BOS (scoring only).
  - 1M MSS = a close beyond the last swing.
  - Displacement is tracked but **not required** for the MSS.
- **Weak:**
  - A weak candle that just closes past a swing counts as an MSS (it only loses score points).
  - No CISD.
- **v4:**
  - MSS requires a displacement candle: body ≥ x × ATR and ≥ y% of its range, closing beyond the swing. The swing must be the one that holds the opposing structure, not just any pivot.
  - BOS = break in the trend direction; MSS = break against it after a sweep.
  - CISD on 1M = a close beyond the open of the last opposite-delivery candle run, with a body filter.

### 3. FVG / IFVG
- **Today:**
  - 1M FVG with a minimum size (ticks / ATR). Only the latest open one per side is kept; it is cleared when a close goes through it or after 60 bars.
  - "IFVG" = a close through the latest opposite open FVG.
  - Only the armed zone of a setup is drawn.
- **Weak:**
  - No displacement or body test on the FVG's middle candle (it is tracked, not required).
  - The opposite FVG used for the IFVG is not validated first.
  - No 5M / 15M FVGs.
- **v4:**
  - FVG valid only if the middle candle is a displacement, the gap ≥ x × ATR, and it is unmitigated. It gets an extra point if it formed after a sweep or at a level.
  - IFVG = a close through a previously **valid** FVG.
  - Zones on 5M and 15M.
  - Invalidation: a close beyond the far edge, or age; drawings are deleted when a zone dies.
  - Subtle shading, capped count.

### 4. Liquidity engine
- **Today (strong):**
  - PDH/PDL, PWH/PWL, prior Asia / London / NY, overnight, OR, 1M and 5M swings, equal highs / lows, local pools.
  - Sweeps are classified valid / unconfirmed / failed breakout / continuation: reclaim close, depth vs session ATR, wick or close-half rejection, RVOL. Graded strong / acceptable.
  - Only the nearest N pools are drawn.
- **Weak:** internal vs external liquidity is not named. Session pools appear only when chart bars align with the session.
- **v4:** keep the engine. Add an internal / external tag (inside or outside the current 15M dealing range) and use it in scoring.

### 5. Order blocks
- **Today:** none.
- **v4:**
  - Candidate = the last opposite candle before a displacement leg.
  - Kept only if the leg makes a BOS or MSS, leaves an FVG, and starts from or sweeps liquidity.
  - It scores higher when it lines up with 15M / 30M structure.
  - Mitigated (traded through to its midpoint, or a close beyond it) = removed.
  - 5M and 15M only; at most 2 per side drawn.

### 6. Opening range & sessions
- **Today:** NY OR 09:30–09:45, exact from the 15m bar, fixed afterwards, with lines / mid / box. Asia / London / NY windows are inputs (pools, no drawing). New York DST is handled.
- **Weak:** OR duration is fixed at 15 min. Sessions are not drawn.
- **v4:** OR duration input (5 / 15 / 30 / 60 min), built live on 1M and fixed when complete. Optional subtle session high / low lines.

### 7. Automatic key levels
- **Today:** pools drawn with styles by kind; OR lines.
- **v4:** one level manager with a category style each (day / week / session / OR / swing / HTF zone). It drops a level within x ticks of a stronger one so lines and labels do not overlap.

### 8. Confluence engine
- **Today:**
  - Score of "priors": sweep grade, pool kind, estimated flow, HTF tag, VWAP, CVD, TP2 room, news, ES.
  - Grades B / A / A+.
  - Three entry models plus ORB, each scored separately.
- **Weak:**
  - Several items can describe the same event: a sweep, its reclaim and flow at the sweep.
  - No 15M, OB or CISD.
  - Not organized as the v4 chain.
- **v4:**
  - One chain: 30M bias → 15M context → liquidity sweep → 5M MSS + displacement → 5M FVG/IFVG/OB zone → return to the zone → 1M CISD → stop beyond the invalidation.
  - Each factor is a measurable condition with an input weight.
  - Deduplication: one event is counted once. A 5M MSS that is also the 1M break counts as MSS only; the zone counts once even if the 15M and 5M zones overlap.
  - Classes:
    - WEAK (score < x);
    - DEVELOPING (score ≥ x and the chain complete up to the zone, waiting for return + CISD);
    - HIGH QUALITY (all required links + score ≥ y).

### 9. Entry decision
- **Today:** LONG / SHORT signals with plan lines and alerts. The board shows what is missing per model.
- **v4:**
  - Direction, 30M / 15M bias, 5M structure, 1M execution, liquidity, zone, CISD, score, class.
  - A plotted candidate only when HIGH QUALITY.
  - "Missing: …" text while DEVELOPING.
  - Alerts for DEVELOPING and for HIGH QUALITY candidates; one per setup ID, on bar close.

### 10. Visual design
- **Today:** a large board, top right, 13–19 rows.
- **v4:** 7-line compact dashboard, bottom left, dark background, small text, green / red / grey. Each line can be hidden.

### 11. Technical
- **Today:**
  - Pine v6, no repaint.
  - Drawing caps of 500 lines / labels and 100 boxes, managed with arrays.
  - 14 of 40 requests; ~410 of 550 scopes.
- **v4:** same rules. New requests: 15M feed and 5M zone feed (17–18 of 40). New drawings are capped and recycled.

### 12. Validation
- **Today:** static checks; the strategy mirrors the indicator; the user compiles. No backtest results have been reported yet.
- **v4:**
  - Same static checks.
  - A test list for each section: Bar Replay steps for HTF sync, FVG / IFVG invalidation, sweeps, MSS / CISD, OR and dashboard.
  - The strategy rebuilt on the v4 engine, so old vs new can be compared.
  - No profitability claim without that comparison.

## Decisions needed before building

1. News, macro tape and daily bias: remove, or replace with simple no-trade time windows?
2. Entry models: replace EARLY / CONTINUATION / ORB with the single v4 chain, or keep ORB as a separate, tagged model?
3. ES confirmation: keep as one optional confluence factor, or remove?
4. Backtest strategy: rebuild it on the v4 engine?
