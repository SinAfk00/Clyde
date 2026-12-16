# Phase 3: Liquidity engine

Files:
- `pine/MNQCore.pine`: library. Phase 2 code is unchanged; the Phase 3 section is appended. Publish it as a **new version (2)**.
- `pine/MNQ_Engine.pine`: the indicator. It replaces the Phase 2 indicator and includes all of Phase 2.

## Install
1. Open the MNQCore library in the Pine Editor, replace all its code with the new `MNQCore.pine`, then **Publish → update the existing publication**. The version becomes 2.
2. Paste `MNQ_Engine.pine` as a new indicator. On the import line, set `YOUR_USERNAME/MNQCore/2`. Remove the Phase 2 indicator from the chart.
3. Request budget: 6 `request.security` calls (240, 60, 30, 5, D, W). All of them use `expr[1]` + `lookahead_on`.

## Pools
| Kind (priority) | Level | Becomes a pool |
|---|---|---|
| 9 PWH / PWL | prior CME week high/low | at the weekly roll (Sun 18:00 ET) |
| 8 PDH / PDL | prior CME day high/low (18:00–17:00) | at the daily roll (18:00 ET) |
| 7 NY H/L | 09:30–16:00 range | 16:00, until the next NY session ends |
| 6 London H/L | 02:00–08:00 range | 08:00 |
| 5 Asia H/L | 18:00–02:00 range | 02:00 |
| 4 OR H/L | 09:30–09:45 range | 09:45 |
| 3 EQH / EQL | 2+ swings within max(2 ticks, 0.10·ATR14) | when the second swing confirms |
| 2 5M swing | 5M pivot, L=3 | first 1m bar after the confirming 5M bar closes |
| 1 1M swing | 1M pivot, L=5 | on the confirming bar |

- A pool can only be swept on bars **after** it became active.
- Penetration removes the pool: its liquidity is taken, whatever the outcome.
- The engine waits for the first CME day roll on the chart (`warming up`), so no pool is built from partial history.
- If the same swing shows up on both 1M and 5M (within 5 minutes), it is counted once, not as equal highs.

## Sweep classification (decided on confirmed bars only)
An event starts on the first bar with high > level + minPen (for highs; mirrored for lows). minPen = max(1 tick, 0.05·ATR), using the ATR of the previous bar. Pools penetrated on the same bar form one event; the most significant pool is primary. Pools penetrated while an event on the same side is still pending are attached to it.

| Class | Rule |
|---|---|
| Valid sweep | reclaim close within 3 bars, depth ≤ 1.0·ATR, (wick ≥ 40% **or** reclaim bar closes in the favourable half), RVOL ≥ 1.0 |
| Unconfirmed sweep | reclaim within 3 bars and depth ok, but rejection or RVOL fails |
| Failed breakout | reclaim after more than 3 bars (or depth > 1·ATR) but within 10 bars |
| Breakout continuation | no reclaim within 10 bars |
| Potential absorption | price reaches a pool (within tolerance) without penetrating it, RVOL ≥ 1.5, and closes back. Volume only, no bid/ask. The pool stays active |

RVOL = volume of the closed bar ÷ the median volume of the same NY minute over the previous 20 sessions. The current bar is excluded. RVOL needs at least 5 sessions; before that it shows n/a and is not used. Most plans load about 14–20 sessions of 1m history, so the baseline is shallower than 20 at first.

Every event has an **ID** (e.g. `BULL-261215-0947-PDL`) and a ✓/✗ checklist in its label tooltip. It also carries the HTF trend tag (information only).

## Choices made where the spec was open (all are inputs)
- Prior NY session = 09:30–16:00 ET.
- 1M swing L=5, 5M swing L=3.
- Max 6 plain swing pools per side. 1M pools expire after 390 bars; 5M and EQ pools after 1440 bars.
- Valid sweep needs RVOL ≥ 1.0 (set 0 to turn this off).
- The wick is measured on the bar that made the extreme.
- Absorption has a 10-bar cooldown per pool and ignores plain swing pools by default.

## Exit test
Setup: a 1m MNQ1! chart on the full Globex session, chart timezone New York. Open the Data Window. (v3.1 removed the "Log liquidity pools & events" option: check pools and sweeps on the chart labels and their tooltips.)

1. **Prior day / week levels.** Open a second MNQ1! chart on D, then on W. The PDH/PDL and PWH/PWL values in the `[POOL] new` log lines must equal the previous D / W candle's high/low. They are created at 18:00 ET (daily) and Sunday 18:00 ET (weekly).
2. **Session levels.** For one day, measure the high/low between 18:00–02:00, 02:00–08:00, 09:30–16:00 and 09:30–09:45. They must match the Asia / London / NY / OR pool values in the log. Each pool must be logged exactly at 02:00 / 08:00 / 16:00 / 09:45, never earlier.
3. **Equal highs/lows.** Find one `equal highs` (or lows) log line. Check that the two swings are within the tolerance shown in the Data Window ("Equal H/L tolerance").
4. **Sweeps in Bar Replay.** Replay a session and step forward one bar at a time:
   - A sweep label appears only on the reclaim bar (or on bar 10 for a continuation), never earlier.
   - Once it appears, it never moves or changes.
   - For 3 events, check the tooltip numbers by hand: penetration > min penetration, depth ≤ ATR (Data Window "ATR 1m (previous bar)"), bars to reclaim, wick %, and RVOL (Data Window).
   - Turn on the failed-breakout and continuation labels and check one of each against the rules.
5. **No repaint.** Note 3 event IDs and their classes during replay. Exit replay: the same IDs must have the same classes on the live chart.
6. **Checks row** must still read `No-lookahead: OK · Intrabar changes: OK`. It now also covers the 5M, D and W requests.
7. **RVOL.** The dashboard shows `n/a · baseline k of 5` on the first sessions of history, then a value and the number of sessions used.
