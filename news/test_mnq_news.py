"""Tests for the news companion. Run: python -m unittest news/test_mnq_news.py

All figures below are made-up FIXTURES for testing the logic. They are not
real releases or headlines.
"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mnq_news as m  # noqa: E402

NY = m.NY


def ny_unix(y, mo, d, hh, mm):
    return int(dt.datetime(y, mo, d, hh, mm, tzinfo=NY).timestamp())


def pine_parse(code: str, today: str) -> dict:
    """Python mirror of MNQCore.parseNews (same field rules), to check the code format round-trips."""
    out = {"evs": [], "hl": None, "score": None, "gen": None, "day": today}
    parts = [p.strip() for p in code.replace("\r", "").replace("\n", "|").split("|")]
    for p in parts:
        if p.startswith("day="):
            out["day"] = p[4:].strip()
    y, mo, d = (int(x) for x in out["day"].split("-"))
    for p in parts:
        if "=" not in p or p.index("=") == 0:
            continue
        k, v = p.split("=", 1)
        k, v = k.strip().lower(), v.strip()
        if k == "gen":
            out["gen"] = int(float(v)) * 1000
        elif k == "score":
            out["score"] = max(-100.0, min(100.0, float(v.replace("+", ""))))
        elif k == "hl":
            f = v.split("~")
            out["hl"] = {"title": f[0].strip(), "source": f[1].strip() if len(f) > 1 else ""}
        elif k == "ev":
            f = v.split("~")
            tok = f[0].strip()
            if ":" in tok:
                hh, mm = (int(x) for x in tok.split(":"))
                t = ny_unix(y, mo, d, hh, mm) * 1000
            else:
                t = int(float(tok)) * 1000
            out["evs"].append({"t": t, "name": f[1].strip(), "impact": f[2].strip().upper() if len(f) > 2 else "M",
                               "actual": f[3].strip() if len(f) > 3 else "", "forecast": f[4].strip() if len(f) > 4 else "",
                               "previous": f[5].strip() if len(f) > 5 else "",
                               "interp": int(f[6].replace("+", "")) if len(f) > 6 and f[6].strip() else None})
    return out


class TestNumbers(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(m.parse_num("0.3%"), 0.3)
        self.assertEqual(m.parse_num("205K"), 205)
        self.assertEqual(m.parse_num("1.2M"), 1200)
        self.assertEqual(m.parse_num("-0.1%"), -0.1)
        self.assertIsNone(m.parse_num(""))
        self.assertIsNone(m.parse_num("n/a"))


class TestInterpretation(unittest.TestCase):
    def ev(self, name, a, f, imp="H"):
        return {"name": name, "actual": a, "forecast": f, "impact": imp, "released": True}

    def test_hot_cpi_is_bearish_in_every_regime(self):
        for reg in ("inflation", "growth", "balanced"):
            e = m.interpret(self.ev("CPI m/m", "0.5%", "0.3%"), reg)
            self.assertEqual(e["interp"], -1, reg)
            self.assertLess(e["pts"], 0)

    def test_core_cpi_matches_core_rule(self):
        self.assertEqual(m.rule_for("Core CPI m/m")[0], "CORE_CPI")

    def test_nfp_depends_on_regime(self):
        self.assertEqual(m.interpret(self.ev("Non-Farm Employment Change", "300K", "180K"), "growth")["interp"], 1)
        self.assertEqual(m.interpret(self.ev("Non-Farm Employment Change", "300K", "180K"), "inflation")["interp"], -1)
        self.assertEqual(m.interpret(self.ev("Non-Farm Employment Change", "300K", "180K"), "balanced")["interp"], 0)

    def test_in_line_is_neutral(self):
        self.assertEqual(m.interpret(self.ev("CPI m/m", "0.3%", "0.3%"), "inflation")["interp"], 0)

    def test_missing_figures_are_not_interpreted(self):
        self.assertIsNone(m.interpret(self.ev("CPI m/m", "", "0.3%"), "inflation")["interp"])
        self.assertIsNone(m.interpret(self.ev("CPI m/m", "0.4%", ""), "inflation")["interp"])
        self.assertIsNone(m.interpret(self.ev("Fed Chair Powell Speaks", "", ""), "inflation")["interp"])
        self.assertIsNone(m.interpret(self.ev("Some Unknown Index", "5", "4"), "inflation")["interp"])

    def test_event_points_capped(self):
        e = m.interpret(self.ev("CPI m/m", "3.0%", "0.3%"), "inflation")
        self.assertEqual(e["pts"], -40.0)
        e = m.interpret(self.ev("CPI m/m", "3.0%", "0.3%", imp="M"), "inflation")
        self.assertEqual(e["pts"], -20.0)


class TestScore(unittest.TestCase):
    def test_caps_and_upcoming_ignored(self):
        now = 1_000_000
        evs = [{"t": now - 60, "pts": -40.0}, {"t": now - 30, "pts": -40.0}, {"t": now + 600, "pts": -40.0}]
        hls = [{"t": now, "interp": -1}] * 10
        score, parts = m.news_score(evs, hls, now)
        self.assertEqual(parts["releases"], -60.0)   # capped, upcoming release ignored
        self.assertEqual(parts["headlines"], -20.0)  # capped
        self.assertEqual(score, -80)

    def test_one_headline_cannot_decide(self):
        score, _ = m.news_score([], [{"t": 0, "interp": 1}], 0)
        self.assertEqual(score, 5)
        self.assertEqual(m.label(score), "Neutral")

    def test_headline_decay(self):
        s0, p0 = m.news_score([], [{"t": 0, "interp": 1}], 0)
        s3, p3 = m.news_score([], [{"t": 0, "interp": 1}], 3 * 3600)
        self.assertAlmostEqual(p3["headlines"], p0["headlines"] / 2, places=1)


class TestProviders(unittest.TestCase):
    def test_ff(self):
        data = [{"title": "CPI m/m", "country": "USD", "date": "2026-12-16T08:30:00-05:00", "impact": "High",
                 "forecast": "0.3%", "previous": "0.2%"},
                {"title": "German thing", "country": "EUR", "date": "2026-12-16T04:00:00-05:00", "impact": "High"},
                {"title": "Tomorrow", "country": "USD", "date": "2026-12-17T08:30:00-05:00", "impact": "High"}]
        out = m.parse_ff(data, dt.date(2026, 12, 16))
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["t"], ny_unix(2026, 12, 16, 8, 30))
        self.assertEqual((out[0]["actual"], out[0]["forecast"], out[0]["impact"]), ("", "0.3%", "H"))

    def test_fmp_utc(self):
        data = [{"date": "2026-12-16 13:30:00", "country": "US", "event": "CPI MoM", "actual": 0.4, "estimate": 0.3,
                 "previous": 0.2, "impact": "High"}]
        out = m.parse_fmp(data, dt.date(2026, 12, 16))
        self.assertEqual(out[0]["t"], ny_unix(2026, 12, 16, 8, 30))   # 13:30 UTC = 08:30 New York (EST)
        self.assertEqual(out[0]["actual"], "0.4")

    def test_merge_fills_actual(self):
        t = ny_unix(2026, 12, 16, 8, 30)
        a = [{"t": t, "name": "CPI m/m", "impact": "H", "actual": "", "forecast": "0.3%", "previous": "0.2%", "source": "ForexFactory"}]
        b = [{"t": t, "name": "CPI MoM", "impact": "H", "actual": "0.4", "forecast": "0.3", "previous": "0.2", "source": "FMP"}]
        out = m.merge_events(a, b)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["actual"], "0.4")
        self.assertIn("FMP", out[0]["source"])


    def test_mm_and_yy_stay_separate(self):
        t = ny_unix(2026, 12, 16, 8, 30)
        a = [{"t": t, "name": "CPI m/m", "impact": "H", "actual": "", "forecast": "0.3%", "previous": "", "source": "A"},
             {"t": t, "name": "CPI y/y", "impact": "H", "actual": "", "forecast": "2.9%", "previous": "", "source": "A"},
             {"t": t, "name": "Core CPI m/m", "impact": "H", "actual": "", "forecast": "0.3%", "previous": "", "source": "A"}]
        self.assertEqual(len(m.merge_events(a)), 3)


class TestCode(unittest.TestCase):
    def test_round_trip_through_pine_rules(self):
        t = ny_unix(2026, 12, 16, 8, 30)
        st = {"generated": t + 120, "day": "2026-12-16", "score": -18,
              "feeds": [{"name": "FMP", "status": "ok"}, {"name": "Finnhub", "status": "failed"}],
              "top_headline": {"title": "Fixture | headline ~ with = bad chars", "source": "TestWire", "t": t, "interp": -1},
              "events": [{"t": t, "name": "CPI m/m", "impact": "H", "actual": "0.4", "forecast": "0.3", "previous": "0.2",
                          "interp": -1, "source": "FMP"},
                         {"t": t + 3600, "name": "Low thing", "impact": "L", "actual": "", "forecast": "", "previous": "",
                          "interp": None, "source": "FMP"}]}
        code = m.build_code(st)
        self.assertTrue(code.startswith("MNQNEWS1|"))
        self.assertIn("src=FMP", code)
        p = pine_parse(code, "2026-12-16")
        self.assertEqual(p["score"], -18)
        self.assertEqual(p["gen"], (t + 120) * 1000)
        self.assertEqual(len(p["evs"]), 1)               # low-impact dropped
        self.assertEqual(p["evs"][0]["t"], t * 1000)
        self.assertEqual(p["evs"][0]["interp"], -1)
        self.assertEqual(p["hl"]["source"], "TestWire")
        self.assertNotIn("|", p["hl"]["title"])

    def test_typed_code_with_ny_time(self):
        p = pine_parse("day=2026-12-16|score=+25|ev=08:30~CPI m/m~H~~0.3%~0.2%", "2026-12-16")
        self.assertEqual(p["evs"][0]["t"], ny_unix(2026, 12, 16, 8, 30) * 1000)
        self.assertEqual(p["evs"][0]["actual"], "")
        self.assertEqual(p["score"], 25)


class TestTime(unittest.TestCase):
    """Morocco has been on permanent UTC+0 since 2026-09-20 (tz database 2026c)."""

    def test_ny_open_in_morocco(self):
        z = m.my_zone("Africa/Casablanca")
        self.assertEqual(m.ny_schedule(dt.date(2026, 12, 16), z)["open"]["local"], "14:30")   # EST: 5 h
        self.assertEqual(m.ny_schedule(dt.date(2027, 7, 15), z)["open"]["local"], "13:30")    # EDT: 4 h
        self.assertEqual(m.ny_schedule(dt.date(2026, 12, 16), z)["or_end"]["local"], "14:45")

    def test_fixed_offset_override(self):
        z = m.my_zone("UTC+1")
        self.assertEqual(m.ny_schedule(dt.date(2026, 12, 16), z)["open"]["local"], "15:30")


if __name__ == "__main__":
    unittest.main()
