# Phase 2: HTF bias engine

Files:
- `pine/MNQCore.pine`: the library (`MNQCore`). The indicator and the later strategy both import it.
- `pine/MNQ_HTF_Bias_Phase2.pine`: the indicator (dashboard, markers, exit-test tools).

## Install
1. Pine Editor → New → Library. Paste `MNQCore.pine`, save it as **MNQCore**, then **Publish script → Private**. Note the version (1 on the first publish).
2. Pine Editor → New → Indicator. Paste `MNQ_HTF_Bias_Phase2.pine`. Change `YOUR_USERNAME` (and `/1` if your version is different) on the `import` line. Add it to a **1-minute MNQ1!** chart.
3. Keep the chart on the full electronic (Globex) session. HTF requests use `syminfo.tickerid`, so they follow the chart's session and adjustment settings.

## How it works
| Item | Rule |
|---|---|
| Swings | `ta.pivothigh/pivotlow(L=3)` on each HTF series |
| BOS | close beyond the last confirmed swing; each swing breaks once; a new swing re-arms the level |
| CHoCH | a BOS against the current state S |
| s_k | S_k; halved if the last BOS is older than M=20 HTF bars; 0 if contradicted |
| t_k | clip((EMA20 − EMA50) / (1.0·ATR14), −1, 1) |
| b_k | 0.7·s_k + 0.3·t_k |
| Displacement | BOS bar body ≥ 1.2·ATR14 (⚡). Recorded only; it does not change the bias |
| B | 0.40·b4H + 0.35·b1H + 0.25·b30M |
| Classes | bullish ≥ +0.25, bearish ≤ −0.25 |
| Alignment | Full / Partial / Conflicting / Weak |
| Labels | Strong Bullish … Strong Bearish |
| Trend tag | `core.trendTag(dir, label)` → With-trend / Neutral / Countertrend |
| P/D | 30M dealing range = last confirmed 30M swing high/low. Display only |

**No repainting.** `core.htfEngine` returns every element as `x[1]`, and it is requested with `lookahead = barmerge.lookahead_on`. That is the `expr[1]` + lookahead_on pattern applied to a tuple. There is one `request.security` per HTF (3 in total).

**One interpretation choice (an input).** Contradiction only counts swings formed *after* the last BOS (default on). Turn it off to compare the last two swings even when they came before the BOS. Then every fresh CHoCH starts at s = 0 until a new swing confirms it.

## Exit test

> v3.5: the exit-test tools (HTF bar boundaries, the lookahead log, the Data Window values) were removed from the indicator to make room for the ES confirmation under TradingView's token limit. Phase 2 passed with them. To repeat this test, use the archived single file from git history (commit 6a015aa, `pine/MNQ_Engine_SingleFile.pine`).

### Test 1: no value changes before its HTF bar closes (Bar Replay)
1. Indicator settings → Exit test: **Show HTF bar boundaries = 4H**, **Lookahead self-check = on** (v3.1: it writes to Pine Logs only if a violation is found; the per-update log was removed). Open the **Data Window** (right sidebar) and **Pine Logs** (Pine Editor → ⋯ → Pine Logs).
2. Chart settings → Symbol → Timezone = (UTC-5) New York, so chart times read in ET.
3. Bar Replay → pick a start around **09:45 ET** on a recent weekday. Step forward one bar at a time (Shift+→).
4. On every 1m bar from 09:45 to 09:59, the dashboard's 4H "HTF bar closed" cell must read **06:00**, and the Data Window "b 4H" / "S 4H" must not change.
5. The first bar where they may change is the **10:00** 1m bar. That is where the orange boundary label appears ("used from 10:00 NY").
6. Repeat for 1H (e.g. 10:59 → 11:00) and 30M (e.g. 10:29 → 10:30) by switching the boundary input.
7. Write down b 4H / b 1H / b 30M / B on 3–4 bars during replay. Exit replay, hover the same bars on the normal chart: the values must be **identical** (that shows no repaint).
8. The dashboard **Checks** row must read `No-lookahead: OK · Intrabar changes: OK` both in replay and on the live chart. Pine Logs must contain no `LOOKAHEAD!` line and no error line.

### Test 2: 4H bar boundaries match CME timing
With boundaries = 4H, check the labels (or the `[4H]` lines in Pine Logs). Each one prints the open→close of the 4H bar just closed in NY and Chicago time. Expected for CME Globex (session 17:00–16:00 CT):

| 4H bar (ET) | (CT) | Notes |
|---|---|---|
| 18:00–22:00 | 17:00–21:00 | Sunday/daily open |
| 22:00–02:00 | 21:00–01:00 | |
| 02:00–06:00 | 01:00–05:00 | |
| 06:00–10:00 | 05:00–09:00 | |
| 10:00–14:00 | 09:00–13:00 | |
| 14:00–17:00 | 13:00–16:00 | short 3-hour bar, ends at the halt |

The bar that closes at 17:00 ET should be "used from 18:00 NY" (the first 1m bar after the halt). On holidays and early closes you will see shorter bars. Cross-check: open a second MNQ1! chart on 4H and compare candle open times. If the boundaries differ from this table, that is a session-setting issue, not a repaint: report what you see before Phase 3.
