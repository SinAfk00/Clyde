# Clyde

MNQ (1m) multi-engine TradingView indicator, built phase by phase in Pine Script v6. v2 adds three entry models (EARLY, CONFIRMED, CONTINUATION) with A+/A/B grades; v3 adds automatic ORH/ORL (09:30–09:45 New York) on every timeframe, ORB and OR-false-break entries, a daily bias (news + live yields, dollar, semis), news-release protection and Morocco local time everywhere. v3.1 fixes the compile errors: the script was over TradingView's limit of 550 code scopes, so the v1 legacy engine was taken out (old vs new now runs against `pine/archive/MNQ_Strategy_v1_SingleFile.pine`). v3.5 adds ES intermarket confirmation: ES is read inside the same script and can confirm a setup, warn (CAUTION) or hold it back. It never creates an entry and never changes stops or targets (see `docs/V3.md`). Not yet backtested on TradingView.

- `pine/MNQ_Engine_SingleFile.pine`: **paste this one** (library built in, works on any plan incl. Essential). Full engine on 1m; view-only (HTF bias + levels) above 1m
- `pine/MNQCore.pine`: shared detection library (source of truth)
- `pine/MNQ_Engine.pine`: indicator that imports the library
- `pine/MNQ_Strategy_SingleFile.pine`: **backtest strategy**, one paste (Phase 7)
- `tools/build_single.py`: regenerates the single-file builds and the strategy
- `docs/PHASE2.md`, `docs/PHASE3.md`, `docs/PHASE4-6.md`, `docs/PHASE7.md`: rules, install steps, exit tests
- `docs/PHASE8.md`: final audit (rule by rule) + troubleshooting when "it does not work"
- `docs/UPGRADE_AUDIT.md`: entry-logic audit (why valid entries were missed)
- `docs/V3.md`: **v3**: opening range, how news reaches the indicator, daily bias, ORB, Morocco time, board, backtest limits
- `news/mnq_news.py`: news companion (calendar, headlines, dashboard, Telegram, the news code for the indicator) + `news/test_mnq_news.py`
- `tools/or_check.py`: opening-range checker for TradingView CSV exports, with a DST self-test
- `docs/V2.md`: **v2 engine**: EARLY / CONFIRMED / CONTINUATION models, score and grades, the simplified board, old vs new backtest steps
