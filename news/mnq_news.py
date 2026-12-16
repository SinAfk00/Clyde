#!/usr/bin/env python3
"""MNQ news companion: today's US economic calendar and market headlines for the
MNQ Engine indicator.

What it does
  1. Fetches today's US releases (time, forecast, previous, actual when
     published) and recent headlines from the providers you enable.
  2. Interprets each release for Nasdaq with a stated rule (surprise vs
     forecast, sign depending on the macro regime you choose), and builds a
     capped news score from -100 to +100.
  3. Shows a local dashboard with every time in YOUR clock (Morocco by
     default) and in New York time, the source and the age of every item, and
     the status of every feed.
  4. Prints a short "news code" that you paste into the indicator's
     News code input. TradingView scripts cannot call the internet, so this
     code is how the news reaches the chart.
  5. Optionally sends Telegram warnings before high-impact releases.

Nothing is invented. A field the provider does not give stays empty, a feed
that fails is shown as failed, and old data is labelled with its age.

Standard library only (Python 3.9+). On Windows also run: pip install tzdata

Examples
  python mnq_news.py --once                  print the code once
  python mnq_news.py --serve 8765            dashboard on http://localhost:8765,
                                             refreshed every 5 minutes
  python mnq_news.py --regime growth --once  interpret releases for a growth-led market

Keys (environment variables, all optional)
  FMP_API_KEY        Financial Modeling Prep: calendar WITH actual figures
  FINNHUB_API_KEY    Finnhub: market and company headlines
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID   Telegram warnings
  MNQ_TZ             your clock, default Africa/Casablanca (e.g. UTC+0 to force)
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import http.server
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    NY = ZoneInfo("America/New_York")
except Exception as exc:  # Windows without the tzdata package
    sys.exit("Time-zone data missing (%s). Run: pip install tzdata" % exc)

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
UA = "mnq-news-companion/1.0"
CODE_VERSION = "MNQNEWS1"


# ─────────────────────────────── time ───────────────────────────────────────
def my_zone(name: str | None = None) -> dt.tzinfo:
    """Your display clock. 'UTC+0' / 'UTC+1' style names give a fixed offset."""
    name = name or os.environ.get("MNQ_TZ", "Africa/Casablanca")
    m = re.fullmatch(r"UTC([+-])(\d{1,2})(?::?(\d{2}))?", name.strip())
    if m:
        mins = int(m.group(2)) * 60 + int(m.group(3) or 0)
        return dt.timezone(dt.timedelta(minutes=mins if m.group(1) == "+" else -mins), name)
    return ZoneInfo(name)


def fmt_both(t: dt.datetime, zone: dt.tzinfo, place: str) -> str:
    return "%s %s (%s New York)" % (t.astimezone(zone).strftime("%H:%M"), place, t.astimezone(NY).strftime("%H:%M"))


def ny_schedule(day: dt.date, zone: dt.tzinfo) -> dict:
    """New York session times for a New York date, in your clock."""
    def at(h, m):
        return dt.datetime(day.year, day.month, day.day, h, m, tzinfo=NY)
    out = {}
    for key, (h, m) in {"premarket": (4, 0), "news_check": (9, 15), "open": (9, 30),
                        "or_end": (9, 45), "close": (16, 0)}.items():
        t = at(h, m)
        out[key] = {"ny": t.strftime("%H:%M"), "local": t.astimezone(zone).strftime("%H:%M"), "unix": int(t.timestamp())}
    return out


# ─────────────────────────────── numbers ────────────────────────────────────
_NUM = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*([%KMBT]?)\s*$", re.I)


def parse_num(x) -> float | None:
    """'0.3%' → 0.3 · '205K' → 205 · '1.2M' → 1200 (thousands) · '' → None."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    m = _NUM.match(str(x).replace(",", ""))
    if not m:
        return None
    v = float(m.group(1))
    mult = {"": 1, "%": 1, "K": 1, "M": 1e3, "B": 1e6, "T": 1e9}[m.group(2).upper()]
    return v * mult


def fmt_val(x) -> str:
    """Display a provider value as given; numbers without units are shown plainly."""
    if x is None:
        return ""
    if isinstance(x, float):
        return ("%.2f" % x).rstrip("0").rstrip(".")
    return str(x).strip()


# ─────────────────────────────── interpretation rules ───────────────────────
# (key, name patterns, typical surprise in the release's own units,
#  sign of "actual above forecast" for Nasdaq per regime)
#  inflation: the market trades rate expectations (hot data = higher yields = bearish NQ)
#  growth:    the market trades growth (strong data = bullish NQ)
#  balanced:  only releases whose direction is clear in both regimes are interpreted
RULES = [
    ("CORE_PCE", [r"core pce"], 0.1, {"inflation": -1, "growth": -1, "balanced": -1}),
    ("PCE", [r"\bpce\b"], 0.1, {"inflation": -1, "growth": -1, "balanced": -1}),
    ("CORE_CPI", [r"core cpi", r"core consumer price"], 0.1, {"inflation": -1, "growth": -1, "balanced": -1}),
    ("CPI", [r"\bcpi\b", r"consumer price index"], 0.1, {"inflation": -1, "growth": -1, "balanced": -1}),
    ("CORE_PPI", [r"core ppi", r"core producer price"], 0.2, {"inflation": -1, "growth": -1, "balanced": -1}),
    ("PPI", [r"\bppi\b", r"producer price index"], 0.2, {"inflation": -1, "growth": -1, "balanced": -1}),
    ("NFP", [r"non-?farm", r"nonfarm payrolls"], 50.0, {"inflation": -1, "growth": 1, "balanced": 0}),
    ("UNEMP", [r"unemployment rate"], 0.1, {"inflation": 1, "growth": -1, "balanced": 0}),
    ("CLAIMS", [r"jobless claims", r"initial claims"], 15.0, {"inflation": 1, "growth": -1, "balanced": 0}),
    ("RETAIL", [r"retail sales"], 0.3, {"inflation": -1, "growth": 1, "balanced": 0}),
    ("GDP", [r"\bgdp\b"], 0.4, {"inflation": 0, "growth": 1, "balanced": 1}),
    ("FED_RATE", [r"federal funds", r"fed interest rate", r"fomc.*rate", r"interest rate decision"], 0.25,
     {"inflation": -1, "growth": -1, "balanced": -1}),
    ("ISM", [r"\bism\b", r"\bpmi\b"], 1.5, {"inflation": 0, "growth": 1, "balanced": 0}),
]
SPEECH = re.compile(r"speaks|speech|testif|press conference|minutes|statement|powell|fed chair|fomc member", re.I)
WATCH = re.compile(r"cpi|ppi|pce|non-?farm|payroll|unemployment|jobless|retail sales|gdp|fomc|federal funds|fed|powell|"
                   r"interest rate|ism|pmi|consumer sentiment|treasury|auction", re.I)


def rule_for(name: str):
    low = name.lower()
    for r in RULES:
        if any(re.search(p, low) for p in r[1]):
            return r
    return None


def interpret(ev: dict, regime: str) -> dict:
    """Adds interp (+1/0/-1/None), pts and why to a release. None = not interpreted."""
    name = ev.get("name", "")
    a, f = parse_num(ev.get("actual")), parse_num(ev.get("forecast"))
    imp_w = {"H": 1.0, "M": 0.5}.get(ev.get("impact", "M"), 0.25)
    ev.update(interp=None, pts=0.0)
    r = rule_for(name)
    if SPEECH.search(name) and not r:
        ev["why"] = "speech / minutes: no figure to compare, read it yourself (no automatic interpretation)"
        return ev
    if r is None:
        ev["why"] = "no rule for this release (not interpreted)"
        return ev
    if a is None:
        ev["why"] = "not released yet" if not ev.get("released") else "released, but the source has no actual figure yet"
        return ev
    if f is None:
        ev["why"] = "no forecast from the source: surprise unknown (not interpreted)"
        return ev
    sign = r[3].get(regime, 0)
    z = (a - f) / r[2]
    if sign == 0:
        ev.update(interp=0, why="%s: direction depends on the regime; '%s' gives no automatic read" % (r[0], regime))
        return ev
    if abs(z) < 0.5:
        ev.update(interp=0, why="in line with the forecast (surprise %.2f typical units)" % z)
        return ev
    pts = max(-40.0, min(40.0, sign * z * 20.0)) * imp_w
    ev.update(interp=1 if pts > 0 else -1, pts=round(pts, 1),
              why="%s %s forecast by %.1f× a typical surprise; rule (%s regime): %s" % (
                  r[0], "above" if a > f else "below", abs(z), regime,
                  "above forecast is bearish for NQ" if sign < 0 else "above forecast is bullish for NQ"))
    return ev


# Headlines: a transparent keyword estimate, not a model. Small weight on purpose.
TECH = re.compile(r"nvidia|nvda|microsoft|msft|apple|aapl|amazon|amzn|alphabet|google|googl|meta\b|broadcom|avgo|"
                  r"\bamd\b|tsmc|semiconductor|chip|\bai\b|artificial intelligence|nasdaq|tech", re.I)
MACRO = re.compile(r"\bfed\b|powell|treasury|yield|inflation|cpi|jobs|payroll|tariff|sanction|war|attack|missile|"
                   r"geopolit|china|taiwan|recession|shutdown|default|rate cut|rate hike", re.I)
POS = re.compile(r"beats?|tops estimates|raises (guidance|outlook)|record (revenue|sales)|surges?|soars?|rate cut|"
                 r"ceasefire|deal reached|approv", re.I)
NEG = re.compile(r"miss(es|ed)?\b|cuts? (guidance|outlook)|warns?|plunges?|tumbles?|export (ban|curb|restriction)|"
                 r"tariffs?|sanctions?|attack|missile|invasion|escalat|rate hike|downgrade|probe|antitrust", re.I)


def headline_read(h: dict) -> dict:
    t = h.get("title", "")
    rel = bool(TECH.search(t) or MACRO.search(t))
    p, n = bool(POS.search(t)), bool(NEG.search(t))
    h["relevant"] = rel
    h["interp"] = (1 if p and not n else -1 if n and not p else 0) if rel else None
    h["why"] = "keyword estimate" if rel else "not Nasdaq-relevant by keywords"
    return h


# ─────────────────────────────── providers ──────────────────────────────────
def http_json(url: str, timeout: int = 20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_ff(day: dt.date) -> list[dict]:
    """ForexFactory weekly calendar (free, no key). Forecast and previous; no actual figures."""
    data = http_json("https://nfs.faireconomy.media/ff_calendar_thisweek.json")
    return parse_ff(data, day)


def parse_ff(data, day: dt.date) -> list[dict]:
    out = []
    for x in data or []:
        if x.get("country") != "USD":
            continue
        try:
            t = dt.datetime.fromisoformat(x["date"])
        except (KeyError, ValueError):
            continue
        if t.astimezone(NY).date() != day:
            continue
        imp = {"High": "H", "Medium": "M", "Low": "L"}.get(x.get("impact", ""), "L")
        out.append({"t": int(t.timestamp()), "name": x.get("title", "").strip(), "impact": imp,
                    "actual": fmt_val(x.get("actual")), "forecast": fmt_val(x.get("forecast")),
                    "previous": fmt_val(x.get("previous")), "source": "ForexFactory"})
    return out


def fetch_fmp(day: dt.date, key: str) -> list[dict]:
    """Financial Modeling Prep economic calendar (key). Includes actual figures once published."""
    q = urllib.parse.urlencode({"from": day.isoformat(), "to": day.isoformat(), "apikey": key})
    last = None
    for base in ("https://financialmodelingprep.com/stable/economic-calendar",
                 "https://financialmodelingprep.com/api/v3/economic_calendar"):
        try:
            return parse_fmp(http_json(base + "?" + q), day)
        except Exception as exc:  # try the other endpoint
            last = exc
    raise last


def parse_fmp(data, day: dt.date) -> list[dict]:
    out = []
    if isinstance(data, dict):
        raise RuntimeError(data.get("Error Message") or data.get("message") or "unexpected reply")
    for x in data or []:
        if x.get("country") not in ("US", "USA", "United States"):
            continue
        try:  # FMP dates are UTC, "YYYY-MM-DD HH:MM:SS"
            t = dt.datetime.strptime(x["date"][:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc)
        except (KeyError, ValueError):
            continue
        if t.astimezone(NY).date() != day:
            continue
        imp = {"High": "H", "Medium": "M", "Low": "L"}.get(str(x.get("impact", "")).title(), "L")
        out.append({"t": int(t.timestamp()), "name": str(x.get("event", "")).strip(), "impact": imp,
                    "actual": fmt_val(x.get("actual")), "forecast": fmt_val(x.get("estimate")),
                    "previous": fmt_val(x.get("previous")), "source": "FMP"})
    return out


def fetch_finnhub(key: str, since: dt.datetime) -> list[dict]:
    data = http_json("https://finnhub.io/api/v1/news?" + urllib.parse.urlencode({"category": "general", "token": key}))
    return parse_finnhub(data, since)


def parse_finnhub(data, since: dt.datetime) -> list[dict]:
    out = []
    for x in data or []:
        try:
            t = int(x["datetime"])
        except (KeyError, TypeError, ValueError):
            continue
        if t < since.timestamp():
            continue
        out.append(headline_read({"t": t, "title": str(x.get("headline", "")).strip(),
                                  "source": str(x.get("source", "")).strip() or "Finnhub", "url": x.get("url", "")}))
    return out


def load_manual(path: Path, day: dt.date) -> dict:
    """news/manual.json: your own events, figures and headlines. Times as HH:MM New York."""
    if not path.exists():
        return {}
    d = json.loads(path.read_text(encoding="utf-8"))
    evs = []
    for e in d.get("events", []):
        hh, mm = (int(v) for v in e["time_ny"].split(":"))
        t = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=NY)
        evs.append({"t": int(t.timestamp()), "name": e["name"], "impact": e.get("impact", "M"),
                    "actual": fmt_val(e.get("actual")), "forecast": fmt_val(e.get("forecast")),
                    "previous": fmt_val(e.get("previous")), "source": e.get("source", "manual")})
    hls = []
    for h in d.get("headlines", []):
        hh, mm = (int(v) for v in h["time_ny"].split(":"))
        t = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=NY)
        hl = headline_read({"t": int(t.timestamp()), "title": h["title"], "source": h.get("source", "manual")})
        if "interp" in h:
            hl["interp"], hl["why"] = int(h["interp"]), "your interpretation"
        hls.append(hl)
    return {"events": evs, "headlines": hls, "adjust": float(d.get("score_adjust", 0))}


def event_key(e: dict) -> tuple:
    """Same minute + same release type + same period (m/m, y/y, q/q) = the same release."""
    low = e["name"].lower()
    r = rule_for(low)
    per = "Y" if re.search(r"y/y|yoy|year", low) else "Q" if re.search(r"q/q|qoq|quarter", low) else \
        "M" if re.search(r"m/m|mom|month", low) else ""
    core = "core" if "core" in low else ""
    return (e["t"] // 60, r[0] if r else re.sub(r"[^a-z]", "", low)[:14], per, core)


def merge_events(*lists: list[dict]) -> list[dict]:
    """Same release from several sources: keep the first, fill its empty fields from the others."""
    out: dict[tuple, dict] = {}
    for lst in lists:
        for e in lst:
            k = event_key(e)
            if k in out:
                for f in ("actual", "forecast", "previous"):
                    if not out[k].get(f) and e.get(f):
                        out[k][f] = e[f]
                        out[k]["source"] += "+" + e["source"]
            else:
                out[k] = dict(e)
    return sorted(out.values(), key=lambda e: e["t"])


# ─────────────────────────────── score ──────────────────────────────────────
def news_score(events: list[dict], headlines: list[dict], now: float, adjust: float = 0.0,
               half_life_h: float = 3.0) -> tuple[float, dict]:
    """Released surprises (capped ±60) + headline estimates (±5 each, decayed, capped ±20) + your adjustment.
    Upcoming releases add nothing: they only warn."""
    ev_pts = sum(e.get("pts", 0.0) for e in events if e["t"] <= now)
    ev_pts = max(-60.0, min(60.0, ev_pts))
    hl_pts = 0.0
    for h in headlines:
        if h.get("interp"):
            age_h = max(0.0, (now - h["t"]) / 3600)
            hl_pts += 5.0 * h["interp"] * 0.5 ** (age_h / half_life_h)
    hl_pts = max(-20.0, min(20.0, hl_pts))
    total = max(-100.0, min(100.0, ev_pts + hl_pts + adjust))
    return round(total), {"releases": round(ev_pts, 1), "headlines": round(hl_pts, 1), "adjust": adjust}


def label(x: float) -> str:
    return "Strong Bullish" if x >= 50 else "Bullish" if x >= 20 else "Strong Bearish" if x <= -50 else \
        "Bearish" if x <= -20 else "Neutral"


# ─────────────────────────────── news code for the indicator ────────────────
def clean(s: str, n: int = 90) -> str:
    s = re.sub(r"[|~=\r\n]+", " ", str(s)).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def build_code(state: dict, max_events: int = 8) -> str:
    parts = [CODE_VERSION, "gen=%d" % state["generated"], "day=" + state["day"], "score=%d" % state["score"]]
    ok = [f["name"] for f in state["feeds"] if f["status"] == "ok"]
    parts.append("src=" + clean("+".join(ok) or "none", 40))
    hl = state.get("top_headline")
    if hl:
        parts.append("hl=%s~%s~%d~%s" % (clean(hl["title"]), clean(hl["source"], 24), hl["t"],
                                         "" if hl.get("interp") is None else "%+d" % hl["interp"]))
    evs = [e for e in state["events"] if e["impact"] in ("H", "M")]
    evs = sorted(evs, key=lambda e: (e["impact"] != "H", e["t"]))[:max_events]
    for e in sorted(evs, key=lambda e: e["t"]):
        parts.append("ev=%d~%s~%s~%s~%s~%s~%s~%s" % (
            e["t"], clean(e["name"], 40), e["impact"], clean(e["actual"], 12), clean(e["forecast"], 12),
            clean(e["previous"], 12), "" if e.get("interp") is None else "%+d" % e["interp"], clean(e["source"], 20)))
    return "|".join(parts)


# ─────────────────────────────── one refresh ────────────────────────────────
def refresh(args, zone: dt.tzinfo) -> dict:
    now = time.time()
    day = dt.datetime.now(NY).date()
    feeds, lists, headlines, adjust = [], [], [], 0.0

    def run(name, fn):
        try:
            res = fn()
            feeds.append({"name": name, "status": "ok", "at": int(time.time()), "items": len(res), "msg": ""})
            return res
        except Exception as exc:
            feeds.append({"name": name, "status": "failed", "at": int(time.time()), "items": 0, "msg": str(exc)[:160]})
            return []

    if args.calendar in ("ff", "both"):
        lists.append(run("ForexFactory", lambda: fetch_ff(day)))
    fmp_key = os.environ.get("FMP_API_KEY")
    if fmp_key and args.calendar in ("fmp", "both"):
        lists.insert(0, run("FMP", lambda: fetch_fmp(day, fmp_key)))
    elif args.calendar in ("fmp", "both"):
        feeds.append({"name": "FMP", "status": "off", "at": None, "items": 0, "msg": "no FMP_API_KEY: actual figures unavailable"})
    fh_key = os.environ.get("FINNHUB_API_KEY")
    since = dt.datetime(day.year, day.month, day.day, tzinfo=NY) - dt.timedelta(hours=6)
    if fh_key:
        headlines += run("Finnhub", lambda: fetch_finnhub(fh_key, since))
    else:
        feeds.append({"name": "Finnhub", "status": "off", "at": None, "items": 0, "msg": "no FINNHUB_API_KEY: no headlines"})
    man = load_manual(Path(args.manual), day) if args.manual else {}
    if man:
        lists.insert(0, man.get("events", []))
        headlines += man.get("headlines", [])
        adjust = man.get("adjust", 0.0)
        feeds.append({"name": "manual.json", "status": "ok", "at": int(time.time()),
                      "items": len(man.get("events", [])) + len(man.get("headlines", [])), "msg": ""})

    events = merge_events(*lists)
    for e in events:
        e["released"] = e["t"] <= now
        interpret(e, args.regime)
    relevant = sorted([h for h in headlines if h.get("relevant")], key=lambda h: h["t"], reverse=True)
    score, parts = news_score(events, relevant, now, adjust)
    top = next((h for h in relevant if h.get("interp")), relevant[0] if relevant else None)
    state = {"generated": int(now), "day": day.isoformat(), "regime": args.regime, "score": score,
             "label": label(score), "parts": parts, "events": events, "headlines": relevant[:25],
             "top_headline": top, "feeds": feeds, "zone": str(zone), "place": args.place,
             "schedule": ny_schedule(day, zone)}
    state["code"] = build_code(state)
    return state


# ─────────────────────────────── Telegram ───────────────────────────────────
def telegram(text: str) -> bool:
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    req = urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % tok, data=data,
                                 headers={"User-Agent": UA})
    try:
        urllib.request.urlopen(req, timeout=15).read()
        return True
    except Exception as exc:
        print("Telegram failed:", exc, file=sys.stderr)
        return False


def notify(state: dict, sent: dict, zone: dt.tzinfo, warn_min: int) -> list[str]:
    """Messages due now (each sent once): pre-release warnings, releases, big score changes."""
    now, place, msgs = time.time(), state["place"], []
    for e in state["events"]:
        if e["impact"] != "H":
            continue
        t = dt.datetime.fromtimestamp(e["t"], dt.timezone.utc)
        k_warn, k_out = "warn:%d:%s" % (e["t"], e["name"]), "out:%d:%s" % (e["t"], e["name"])
        if 0 < e["t"] - now <= warn_min * 60 and k_warn not in sent:
            msgs.append("⚠ MNQ: %s at %s, in %d min. Forecast %s, previous %s. Expect volatility; wait for price to confirm."
                        % (e["name"], fmt_both(t, zone, place), round((e["t"] - now) / 60),
                           e["forecast"] or "n/a", e["previous"] or "n/a"))
            sent[k_warn] = int(now)
        if e["actual"] and e["t"] <= now and k_out not in sent:
            msgs.append("MNQ: %s released at %s. Actual %s vs forecast %s (previous %s) → %s. %s" % (
                e["name"], fmt_both(t, zone, place), e["actual"], e["forecast"] or "n/a", e["previous"] or "n/a",
                {1: "bullish for NQ", -1: "bearish for NQ", 0: "neutral"}.get(e["interp"], "not interpreted"), e.get("why", "")))
            sent[k_out] = int(now)
    last = sent.get("score")
    if last is None or abs(state["score"] - last) >= 20:
        if last is not None:
            msgs.append("MNQ news score %+d → %+d (%s). Paste the new code into the indicator." % (last, state["score"], state["label"]))
        sent["score"] = state["score"]
    return msgs


# ─────────────────────────────── dashboard ──────────────────────────────────
def dashboard_html(state: dict, zone: dt.tzinfo) -> str:
    e = html.escape
    place = state["place"]
    now = time.time()

    def t2(u):
        return fmt_both(dt.datetime.fromtimestamp(u, dt.timezone.utc), zone, place) if u else "n/a"

    def age(u):
        return "n/a" if not u else "%d min ago" % ((now - u) // 60)
    rows = []
    for x in state["events"]:
        interp = {1: "bullish", -1: "bearish", 0: "neutral"}.get(x.get("interp"), "—")
        rows.append("<tr class='i%s'><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s<br><small>%s</small></td><td>%s</td></tr>" % (
            x["impact"], e(t2(x["t"])), e(x["name"]), x["impact"], e(x["actual"] or "—"), e(x["forecast"] or "—"),
            e(x["previous"] or "—"), interp, e(x.get("why", "")), e(x["source"])))
    hls = "".join("<li><b>%s</b> <small>%s · %s · %s</small></li>" % (
        e(h["title"]), e(h["source"]), e(t2(h["t"])), {1: "bullish (kw)", -1: "bearish (kw)", 0: "neutral"}.get(h.get("interp"), "—"))
        for h in state["headlines"][:12]) or "<li>No headlines (no feed enabled, or nothing relevant).</li>"
    feeds = "".join("<li class='%s'>%s: %s · %s · %d items %s</li>" % (
        f["status"], e(f["name"]), f["status"].upper(), age(f["at"]), f["items"], e(f["msg"])) for f in state["feeds"])
    sch = state["schedule"]
    sched = " · ".join("%s <b>%s</b> <small>(%s NY)</small>" % (k.replace("_", " "), v["local"], v["ny"]) for k, v in sch.items())
    stale = now - state["generated"] > 15 * 60
    return """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="60">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MNQ news</title><style>
body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#111316;color:#e8eaed}main{max-width:1000px;margin:auto;padding:16px}
h1{font-size:26px;margin:4px 0}h2{font-size:18px;margin:22px 0 6px}table{border-collapse:collapse;width:100%%;font-size:14px}
td,th{border-bottom:1px solid #2a2e35;padding:6px;text-align:left;vertical-align:top}.iH td{background:#2b1c1c}
.bull{color:#26a69a}.bear{color:#ef5350}.neu{color:#9aa0a6}.failed{color:#ef5350}.off{color:#9aa0a6}.ok{color:#26a69a}
textarea{width:100%%;height:90px;background:#1b1e23;color:#e8eaed;border:1px solid #333;font:12px monospace}
.warn{background:#4a3000;padding:8px;border-radius:8px}small{color:#9aa0a6}</style></head><body><main>
<h1>MNQ news · <span class="%s">%+d %s</span></h1>
<p>Your clock: <b>%s</b> %s · generated %s (%s) · regime: %s</p>%s
<p>New York session in your time: %s</p>
<h2>Code for the indicator (Settings → News code)</h2><textarea readonly onclick="this.select()">%s</textarea>
<h2>Today's US releases</h2><table><tr><th>Time</th><th>Event</th><th>Imp.</th><th>Actual</th><th>Forecast</th><th>Previous</th><th>Read for NQ</th><th>Source</th></tr>%s</table>
<h2>Headlines</h2><ul>%s</ul>
<h2>Feeds</h2><ul>%s</ul>
<p><small>Score = released surprises (rules per release, capped ±60) + headline keyword estimates (capped ±20) + your adjustment.
Not a probability. Treasury yields, the dollar and semiconductors are read live by the indicator itself.</small></p>
</main></body></html>""" % (
        "bull" if state["score"] >= 20 else "bear" if state["score"] <= -20 else "neu", state["score"], state["label"],
        e(dt.datetime.now(zone).strftime("%H:%M")), e(place), e(t2(state["generated"])), age(state["generated"]),
        e(state["regime"]), "<p class='warn'>⚠ This page is more than 15 minutes old: the companion is not refreshing.</p>" if stale else "",
        sched, e(state["code"]), "".join(rows) or "<tr><td colspan=8>No US releases found for today (or the calendar feed failed: see Feeds).</td></tr>",
        hls, feeds)


def serve(port: int, holder: dict, zone: dt.tzinfo):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            st = holder.get("state")
            if st is None:
                body, ctype = b"starting...", "text/plain"
            elif self.path.startswith("/code"):
                body, ctype = st["code"].encode(), "text/plain; charset=utf-8"
            elif self.path.startswith("/state"):
                body, ctype = json.dumps(st, indent=1).encode(), "application/json"
            else:
                body, ctype = dashboard_html(st, zone).encode(), "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("Dashboard: http://localhost:%d  (code only: /code)" % port)


# ─────────────────────────────── main ───────────────────────────────────────
def main(argv=None):
    ap = argparse.ArgumentParser(description="MNQ news companion")
    ap.add_argument("--once", action="store_true", help="refresh once, print the code and exit")
    ap.add_argument("--serve", type=int, metavar="PORT", help="local dashboard on this port")
    ap.add_argument("--every", type=int, default=300, help="seconds between refreshes (default 300)")
    ap.add_argument("--calendar", choices=["ff", "fmp", "both"], default="both")
    ap.add_argument("--regime", choices=["inflation", "growth", "balanced"], default="balanced",
                    help="how releases are read for Nasdaq (default balanced: only unambiguous releases)")
    ap.add_argument("--manual", default=str(HERE / "manual.json"), help="your own events / figures (JSON)")
    ap.add_argument("--warn", type=int, default=15, help="Telegram warning N minutes before high-impact releases")
    ap.add_argument("--tz", default=None, help="your clock (default MNQ_TZ or Africa/Casablanca)")
    ap.add_argument("--place", default="Morocco")
    args = ap.parse_args(argv)
    zone = my_zone(args.tz)
    OUT.mkdir(exist_ok=True)
    sent_path = OUT / "sent.json"
    sent = json.loads(sent_path.read_text()) if sent_path.exists() else {}
    holder: dict = {}
    if args.serve:
        serve(args.serve, holder, zone)
    while True:
        st = refresh(args, zone)
        holder["state"] = st
        (OUT / "state.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
        (OUT / "code.txt").write_text(st["code"], encoding="utf-8")
        for m in notify(st, sent, zone, args.warn):
            print("notify:", m)
            telegram(m)
        sent_path.write_text(json.dumps(sent), encoding="utf-8")
        print("[%s %s] score %+d %s · feeds: %s" % (dt.datetime.now(zone).strftime("%H:%M"), args.place, st["score"],
              st["label"], ", ".join("%s %s" % (f["name"], f["status"]) for f in st["feeds"])))
        print("NEWS CODE →", st["code"])
        if args.once:
            return st
        time.sleep(max(60, args.every))


if __name__ == "__main__":
    main()
