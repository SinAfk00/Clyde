# Clyde

MNQ (1m) multi-engine TradingView indicator, built phase by phase in Pine Script v6. v2 adds three entry models (EARLY, CONFIRMED, CONTINUATION) with A+/A/B grades; the legacy engine stays selectable for comparison. Not yet compiled or backtested on TradingView.

- `pine/MNQ_Engine_SingleFile.pine`: **paste this one** (library built in, works on any plan incl. Essential). Full engine on 1m; view-only (HTF bias + levels) above 1m
- `pine/MNQCore.pine`: shared detection library (source of truth)
- `pine/MNQ_Engine.pine`: indicator that imports the library
- `pine/MNQ_Strategy_SingleFile.pine`: **backtest strategy**, one paste (Phase 7)
- `tools/build_single.py`: regenerates the single-file builds and the strategy
- `docs/PHASE2.md`, `docs/PHASE3.md`, `docs/PHASE4-6.md`, `docs/PHASE7.md`: rules, install steps, exit tests
- `docs/PHASE8.md`: final audit (rule by rule) + troubleshooting when "it does not work"
- `docs/UPGRADE_AUDIT.md`: entry-logic audit (why valid entries were missed)
- `docs/V2.md`: **v2 engine**: EARLY / CONFIRMED / CONTINUATION models, score and grades, the simplified board, old vs new backtest steps
