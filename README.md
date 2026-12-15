# Clyde

MNQ (1m) multi-engine TradingView indicator, built phase by phase in Pine Script v6.

- `pine/MNQ_Engine_SingleFile.pine`: **paste this one** (library built in, works on any plan incl. Essential). Full engine on 1m; view-only (HTF bias + levels) above 1m
- `pine/MNQCore.pine`: shared detection library (source of truth)
- `pine/MNQ_Engine.pine`: indicator that imports the library
- `pine/MNQ_Strategy_SingleFile.pine`: **backtest strategy**, one paste (Phase 7)
- `tools/build_single.py`: regenerates the single-file builds and the strategy
- `docs/PHASE2.md`, `docs/PHASE3.md`, `docs/PHASE4-6.md`, `docs/PHASE7.md`: rules, install steps, exit tests
- `docs/PHASE8.md`: final audit (rule by rule) + troubleshooting when "it does not work"
