# Clyde

MNQ (1m) TradingView indicator in Pine Script v6. **v5 is the MNQ Map: multi-session market structure and level mapping, analysis only.** It maps 4H / 1H / 30M / 15M / 5M / 1M structure (MSS / BOS), FVG / IFVG, order blocks, supply / demand, CISD, liquidity (BSL / SSL, EQH / EQL, swing liquidity, graded sweeps), the Asia / London / NY sessions with the opening range, PDH / PDL / PDC and multi-timeframe confluence, with a small dashboard in the bottom left. It never says buy or sell: no entries, no stops, no targets, no trade alerts. See `docs/MAP.md` (architecture, change log, detection logic, limitations and repaint risks). v5 is not yet compiled on TradingView: try it on Paper Trading first. v4 (the entry engine) and older versions are kept in `pine/archive/`.

- `pine/MNQ_Engine_SingleFile.pine`: **paste this one** (library built in, works on any plan incl. Essential). Full map on 1m; on a higher chart the 1M layer and anything below the chart switch off
- `docs/MAP.md`: **v5 map**: what changed and why, how each detection works, the quality points, the dashboard, delays and limits
- `pine/MNQCore.pine`: shared detection library (source of truth, version 8)
- `pine/MNQ_Engine.pine`: indicator that imports the library
- `tools/build_single.py`: regenerates the single-file build
- `pine/archive/MNQ_Engine_v4_SingleFile.pine`, `pine/archive/MNQ_Strategy_v4_SingleFile.pine`: v4 entry engine and its backtest, unchanged (`docs/V4.md`, `docs/V4_AUDIT.md`)
- `pine/archive/MNQ_Engine_v3_SingleFile.pine`, `pine/archive/MNQ_Strategy_v3_SingleFile.pine`: v3.6 (`docs/V3.md`)
- `docs/PHASE2.md` … `docs/PHASE8.md`, `docs/UPGRADE_AUDIT.md`, `docs/V2.md`: history of the earlier versions
- `news/mnq_news.py`: news companion (v3 only) + `news/test_mnq_news.py`
- `tools/or_check.py`: opening-range checker for TradingView CSV exports, with a DST self-test
