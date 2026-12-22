# Clyde

MNQ (1m) TradingView indicator in Pine Script v6. **v6 is the MNQ Map with four separate layers, 1M · 5M · 15M · 1H, analysis only.** Each layer has its own BSL / SSL liquidity lines, FVG, IFVG, CISD, and optionally order blocks and MSS / BOS. Each element carries its timeframe tag and has its own line style, and timeframes are never merged. Session levels (Asia, opening range, PDH / PDL …) are shown in grey, with a small dashboard and legend. It never says buy or sell: no entries, no stops, no targets, no alerts. See `docs/MAP.md` for what changed and why, the detection logic, and the limits and repaint risks. v6 is not yet compiled on TradingView: try it on Paper Trading first.

- `pine/MNQ_Engine_SingleFile.pine`: **paste this one** (library built in, works on any plan incl. Essential)
- `docs/MAP.md`: v6 map: inspection of v5, architecture, detection logic, dashboard, delays and limits
- `pine/MNQCore.pine`: shared detection library (source of truth, version 8)
- `pine/MNQ_Engine.pine`: indicator that imports the library
- `tools/build_single.py`: regenerates the single-file build
- `pine/archive/MNQ_Map_v5_SingleFile.pine`: v5 map (6 timeframes, confluence, graded sweeps)
- `pine/archive/MNQ_Engine_v4_SingleFile.pine`, `pine/archive/MNQ_Strategy_v4_SingleFile.pine`: v4 entry engine and its backtest (`docs/V4.md`, `docs/V4_AUDIT.md`)
- `pine/archive/MNQ_Engine_v3_SingleFile.pine`, `pine/archive/MNQ_Strategy_v3_SingleFile.pine`: v3.6 (`docs/V3.md`)
- `docs/PHASE2.md` … `docs/PHASE8.md`, `docs/UPGRADE_AUDIT.md`, `docs/V2.md`: history of the earlier versions
- `news/mnq_news.py`: news companion (v3 only) + `news/test_mnq_news.py`
- `tools/or_check.py`: opening-range checker for TradingView CSV exports, with a DST self-test
