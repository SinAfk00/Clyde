#!/usr/bin/env python3
"""Opening-range check: ORH / ORL = high / low of 09:30-09:45 New York, per day.

  python tools/or_check.py --selftest            synthetic data across DST changes
  python tools/or_check.py MNQ_1m.csv            your TradingView export ("Export chart data")

For a CSV it prints, per New York day: ORH, ORL, width, the OR window in your
clock (Morocco by default), the first close above ORH / below ORL after 09:45
and whether price closed back inside the range within 15 bars (a false
breakout candidate). Compare the ORH / ORL with the indicator's lines.
Standard library only. Windows: pip install tzdata.
"""
import argparse
import csv
import datetime as dt
import sys
from collections import OrderedDict
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")


def read_csv(path):
    """TradingView export: time (UNIX seconds or ISO), open, high, low, close[, Volume]."""
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        cols = {c.lower().strip(): c for c in rd.fieldnames or []}
        for r in rd:
            raw = r[cols["time"]].strip()
            t = dt.datetime.fromtimestamp(int(float(raw)), dt.timezone.utc) if raw.replace(".", "").isdigit() \
                else dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=dt.timezone.utc)
            rows.append((t, float(r[cols["open"]]), float(r[cols["high"]]), float(r[cols["low"]]), float(r[cols["close"]])))
    rows.sort()
    return rows


def opening_ranges(rows, bar_minutes=1):
    """{NY date: [orh, orl, first_bar_utc]} from bars whose OPEN is in [09:30, 09:45) New York."""
    out = OrderedDict()
    for t, o, h, l, c in rows:
        n = t.astimezone(NY)
        m = n.hour * 60 + n.minute
        if 570 <= m < 585 and m + bar_minutes <= 585:
            d = n.date()
            if d not in out:
                out[d] = [h, l, t]
            else:
                out[d][0] = max(out[d][0], h)
                out[d][1] = min(out[d][1], l)
    return out


def breakouts(rows, ors):
    res = {}
    for d, (orh, orl, _) in ors.items():
        day = [(t, o, h, l, c) for (t, o, h, l, c) in rows if t.astimezone(NY).date() == d
               and 585 <= t.astimezone(NY).hour * 60 + t.astimezone(NY).minute < 960]
        info = {"up": None, "dn": None, "up_fail": False, "dn_fail": False}
        for i, (t, o, h, l, c) in enumerate(day):
            if info["up"] is None and c > orh:
                info["up"] = t
                info["up_fail"] = any(x[4] < orh for x in day[i + 1:i + 16])
            if info["dn"] is None and c < orl:
                info["dn"] = t
                info["dn_fail"] = any(x[4] > orl for x in day[i + 1:i + 16])
        res[d] = info
    return res


def selftest(zone):
    """Synthetic 1m bars around both clock changes: the OR must always be 09:30-09:45 New York."""
    days = [dt.date(2026, 3, 6), dt.date(2026, 3, 9), dt.date(2026, 10, 30), dt.date(2026, 11, 2),
            dt.date(2026, 12, 16), dt.date(2027, 3, 12), dt.date(2027, 3, 15), dt.date(2027, 7, 15)]
    ok = True
    for d in days:
        rows = []
        start = dt.datetime(d.year, d.month, d.day, 9, 0, tzinfo=NY).astimezone(dt.timezone.utc)
        for k in range(120):  # 09:00-10:59 New York
            t = start + dt.timedelta(minutes=k)
            m = t.astimezone(NY).hour * 60 + t.astimezone(NY).minute
            base = 100.0 + k * 0.01
            hi = base + (5.0 if m == 575 else 0.5)        # 09:35 bar holds the range high
            lo = base - (5.0 if m == 582 else 0.5)        # 09:42 bar holds the range low
            if m in (569, 585):                           # 09:29 and 09:45: bigger, must be EXCLUDED
                hi, lo = base + 50, base - 50
            rows.append((t, base, hi, lo, base))
        orh, orl, t0 = opening_ranges(rows)[d]
        exp_h, exp_l = 100.0 + 35 * 0.01 + 5.0, 100.0 + 42 * 0.01 - 5.0
        good = abs(orh - exp_h) < 1e-9 and abs(orl - exp_l) < 1e-9
        ok &= good
        print("%s  OR %s–%s New York = %s–%s %s  ORH %.2f ORL %.2f  %s" % (
            d, t0.astimezone(NY).strftime("%H:%M"), (t0 + dt.timedelta(minutes=15)).astimezone(NY).strftime("%H:%M"),
            t0.astimezone(zone).strftime("%H:%M"), (t0 + dt.timedelta(minutes=15)).astimezone(zone).strftime("%H:%M"),
            zone, orh, orl, "OK" if good else "WRONG"))
    print("SELF-TEST", "PASSED" if ok else "FAILED")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--tz", default="Africa/Casablanca")
    a = ap.parse_args()
    zone = ZoneInfo(a.tz)
    if a.selftest or not a.csv:
        sys.exit(0 if selftest(zone) else 1)
    rows = read_csv(a.csv)
    step = min((rows[i + 1][0] - rows[i][0]).total_seconds() for i in range(min(len(rows) - 1, 500))) / 60
    ors = opening_ranges(rows, int(step))
    br = breakouts(rows, ors)
    n_up = n_dn = f_up = f_dn = 0
    print("NY date     ORH        ORL        width   OR in %s   first break (New York)" % a.tz)
    for d, (h, l, t0) in ors.items():
        b = br[d]
        n_up += b["up"] is not None
        n_dn += b["dn"] is not None
        f_up += b["up_fail"]
        f_dn += b["dn_fail"]
        print("%s  %-9.2f  %-9.2f  %-6.2f  %s–%s   %s%s" % (
            d, h, l, h - l, t0.astimezone(zone).strftime("%H:%M"), (t0 + dt.timedelta(minutes=15)).astimezone(zone).strftime("%H:%M"),
            ("up " + b["up"].astimezone(NY).strftime("%H:%M") + (" (back inside: false-break candidate)" if b["up_fail"] else "")) if b["up"] else "",
            ("  down " + b["dn"].astimezone(NY).strftime("%H:%M") + (" (back inside: false-break candidate)" if b["dn_fail"] else "")) if b["dn"] else ""))
    print("\n%d days · breaks up %d (back inside within 15 bars: %d) · breaks down %d (back inside: %d)" % (len(ors), n_up, f_up, n_dn, f_dn))
    if step > 15 or 15 % step:
        print("Note: %g-minute bars cannot build 09:30-09:45 exactly; use 1m, 3m, 5m or 15m data." % step)


if __name__ == "__main__":
    main()
