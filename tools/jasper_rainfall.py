# SPDX-License-Identifier: Apache-2.0
"""Offline calendar bounds for a candidate daily rainfall layout, assuming fixed 09:00 readings."""
import csv
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "conductor/verification/continuation-20261218/hazards/jasper/protocol.json"
PROTOCOL_SHA256 = "18bd90fc69eeea9c568fb6ff674e16d883bf3e4db5a1c9fba70afe30f55dbf5e"
AEST = timezone(timedelta(hours=10))
HEADER = ["Product code", "Bureau of Meteorology station number", "Year", "Month", "Day",
          "Rainfall amount (millimetres)", "Period over which rainfall was measured (days)", "Quality"]


def periods(raw, station):
    """Accept one ordered station series. Keep disjoint, quality-checked periods only."""
    if not isinstance(station, str) or not re.fullmatch(r"[0-9]{6}", station):
        raise ValueError("expected one six-digit station")
    rows = csv.reader(StringIO(raw.decode("ascii"), newline=""), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("different daily rainfall header")
    last_label = previous_end = None
    intervals = []
    for product, site, y, m, d, amount, days, quality in rows:
        if product != "IDCJAC0009" or site != station:
            raise ValueError("different product or station")
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", f"{y}-{m}-{d}"):
            raise ValueError("ambiguous reading date")
        end = datetime.combine(date(int(y), int(m), int(d)), time(9), AEST)
        if last_label is not None and end <= last_label:
            raise ValueError("duplicate or reversed observation label")
        last_label = end
        if not amount and not days and not quality:
            continue
        if (not re.fullmatch(r"(0|[1-9][0-9]{0,5})\.[0-9]", amount)
                or not re.fullmatch(r"[1-9][0-9]{0,2}", days) or quality not in ("Y", "N", "")):
            raise ValueError("unknown amount, period or quality")
        start = end - timedelta(days=int(days))
        if previous_end is not None and start < previous_end:
            raise ValueError("overlapping accumulation periods")
        previous_end = end
        if quality == "Y":
            intervals.append((start, end, int(amount.replace(".", ""))))
    if last_label is None:
        raise ValueError("no station rows")
    return intervals


def window(dates, intervals):
    first, last = map(date.fromisoformat, dates)
    start = datetime.combine(first, time(), AEST)
    end = datetime.combine(last + timedelta(days=1), time(), AEST)
    covered = timedelta()
    contained = crossing = lower = upper = 0
    for left, right, amount in intervals:
        if right <= start or left >= end:
            continue
        covered += min(right, end) - max(left, start)
        upper += amount
        if start <= left and right <= end:
            lower += amount
            contained += 1
        else:
            crossing += 1
    return dict(start=start.isoformat(), end_exclusive=end.isoformat(),
                hours_covered=covered // timedelta(hours=1), contained_periods=contained,
                crossing_periods=crossing, bounds=[lower, upper if covered == end-start else None])


def compare(raw, *, station, expected_sha256):
    """Bound a difference conditionally. Never certify a station, source or measurement clock."""
    if type(raw) is not bytes or not 0 < len(raw) <= 16*1024*1024 or sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("different or unbounded edition")
    lock = PROTOCOL.read_bytes()
    if sha256(lock).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("changed Jasper dates")
    protocol = json.loads(lock)
    try:
        intervals = periods(raw, station)
    except (csv.Error, OverflowError) as exc:
        raise ValueError("invalid station series") from exc
    event = window(protocol["event_local_inclusive"], intervals)
    comparison = window(protocol["comparison_local_inclusive"], intervals)
    lo, hi = event["bounds"]
    prior_lo, prior_hi = comparison["bounds"]
    paired = None if hi is None or prior_hi is None else [lo-prior_hi, hi-prior_lo]
    return dict(status="conditional_calendar_bounds" if paired is not None else "incomplete_period_support",
                input_sha256=expected_sha256, protocol_sha256=PROTOCOL_SHA256,
                timezone=protocol["timezone"], assumed_reading_time="09:00:00+10:00",
                unit="tenths of a millimetre", event=event, comparison=comparison,
                difference_bounds=paired,
                permissions=dict(source_verified=False, aws_identity=False, analytical_admission=False,
                                 flood_attribution=False, calibration=False, redistribution=False,
                                 publication=False))
