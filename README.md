# Clyde

MNQ (1m) TradingView indicator in Pine Script v6. **v4 is a multi-timeframe confluence engine** (30M → 15M → 5M → 1M). It has one entry model: a liquidity sweep, then a 5M MSS with displacement from the sweep leg, then a 5M FVG / IFVG / order block from that leg, a return into the zone and a 1M CISD. Only a complete chain with a HIGH QUALITY score (weighted 0–100, not a probability) gives an entry candidate. The dashboard is a compact one in the bottom left; ES stays as an optional confluence factor. News, the macro tape, the daily bias and the v3 entry models were removed (see `docs/V4.md` and the audit `docs/V4_AUDIT.md`). v4 is not yet compiled or backtested on TradingView: test it on Paper Trading first. The v3.6 files are kept in `pine/archive/`.

- `pine/MNQ_Engine_SingleFile.pine`: **paste this one** (library built in, works on any plan incl. Essential). Full engine on 1m; view-only (bias, levels, HTF zones) above 1m
- `docs/V4.md`: **v4**: the chain, how each detection works (MSS, FVG, IFVG, OB, sweeps, CISD, OR), the score, the dashboard, alerts, v3 vs v4 backtest, validation checklist
- `pine/archive/MNQ_Engine_v3_SingleFile.pine`, `pine/archive/MNQ_Strategy_v3_SingleFile.pine`: v3.6, unchanged (to go back, and for the v3 vs v4 backtest comparison)
- `pine/MNQCore.pine`: shared detection library (source of truth)
- `pine/MNQ_Engine.pine`: indicator that imports the library
- `pine/MNQ_Strategy_SingleFile.pine`: **backtest strategy**, one paste: the exact v4 logic
- `tools/build_single.py`: regenerates the single-file builds and the strategy
- `docs/PHASE2.md`, `docs/PHASE3.md`, `docs/PHASE4-6.md`, `docs/PHASE7.md`: rules, install steps, exit tests
- `docs/PHASE8.md`: final audit (rule by rule) + troubleshooting when "it does not work"
- `docs/UPGRADE_AUDIT.md`: entry-logic audit (why valid entries were missed)
- `docs/V3.md`: **v3**: opening range, how news reaches the indicator, daily bias, ORB, Morocco time, board, backtest limits
- `news/mnq_news.py`: news companion (v3 only: v4 no longer reads the news code) (calendar, headlines, dashboard, Telegram, the news code for the indicator) + `news/test_mnq_news.py`
- `tools/or_check.py`: opening-range checker for TradingView CSV exports, with a DST self-test
- `docs/V2.md`: **v2 engine**: EARLY / CONFIRMED / CONTINUATION models, score and grades, the simplified board, old vs new backtest steps
