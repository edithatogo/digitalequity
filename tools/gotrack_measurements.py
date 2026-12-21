#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Qualify original GoTrack measurements without fitting or admitting a holdout."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path
import re
from statistics import median
import sys

if __package__:
    from .calibration_protocol import require
    from .edition_bytes import read_edition
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from calibration_protocol import require
    from edition_bytes import read_edition


TRACK_FIELDS = ["id", "id_android", "speed", "time", "distance", "rating",
                "rating_bus", "rating_weather", "car_or_bus", "linha"]
POINT_FIELDS = ["id", "latitude", "longitude", "track_id", "time"]
EDITIONS = {
    "go_track_tracks.csv":
        (11142, "cabbef5443854b73239fbf590b49a05cd50135ea6504233db7a796dc5ee910d7"),
    "go_track_trackspoints.csv":
        (1088006, "1130fc4a5f4a7bac236e60ca1826ded274ecba63eee5c340acfe6a2f825175a2"),
}
SOURCE_TIMEZONE = timezone(timedelta(hours=-3))
TOLERANCE_KM = Decimal("0.000001")


def table(raw, headers):
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(next(reader, None) == headers, "unexpected GoTrack header")
    rows = list(reader)
    require(rows and all(len(row) == len(headers) for row in rows),
            "empty or malformed GoTrack table")
    return rows


def identity(value):
    require(re.fullmatch(r"[0-9]{1,64}", value), "invalid GoTrack identifier")
    return int(value)


def decimal(value):
    require(value and len(value) <= 64 and value.strip() == value,
            "invalid GoTrack numeric field")
    try:
        result = Decimal(value)
    except InvalidOperation:
        require(False, "invalid GoTrack numeric field")
    require(result.is_finite() and abs(result) <= Decimal("1e12"),
            "invalid or nonfinite GoTrack numeric field")
    return result


def clock(value):
    require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", value),
            "unexpected GoTrack clock format")
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=SOURCE_TIMEZONE)
    except ValueError:
        require(False, "invalid GoTrack clock")


def canonical(value):
    if value == 0:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def utc(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gap_summary(values):
    return {"count": len(values), "min": min(values) if values else None,
            "median": median(values) if values else None,
            "max": max(values) if values else None}


def read_sources(directory):
    return [read_edition(directory / name, count, digest)
            for name, (count, digest) in EDITIONS.items()]


def assess(tracks_raw, points_raw):
    tracks = {}
    modes = Counter()
    devices = Counter()
    minute_matches = unscaled_matches = 0
    for row in table(tracks_raw, TRACK_FIELDS):
        key, device = identity(row[0]), identity(row[1])
        require(key not in tracks, "duplicate GoTrack track identifier")
        require(row[8] in ("1", "2"), "unknown GoTrack transport mode")
        speed, duration, distance = map(decimal, row[2:5])
        require(min(speed, duration, distance) >= 0, "negative GoTrack summary")
        mode = "car" if row[8] == "1" else "bus"
        tracks[key] = (device, mode, duration)
        modes[mode] += 1
        devices[device] += 1
        # The author documents minutes. An unscaled match is a contradiction,
        # never permission to replace the source unit with inferred hours.
        minute_matches += abs(speed * duration / 60 - distance) <= TOLERANCE_KM
        unscaled_matches += abs(speed * duration - distance) <= TOLERANCE_KM

    point_ids = set()
    by_track = defaultdict(list)
    coordinates = defaultdict(set)
    contents = []
    within_track_contents = set()
    for row in table(points_raw, POINT_FIELDS):
        key, track = identity(row[0]), identity(row[3])
        require(key not in point_ids, "duplicate GoTrack point identifier")
        require(track in tracks, "orphan GoTrack point")
        latitude, longitude = decimal(row[1]), decimal(row[2])
        require(-90 <= latitude <= 90 and -180 <= longitude <= 180,
                "GoTrack coordinate outside valid range")
        time = clock(row[4])
        point_ids.add(key)
        by_track[track].append(time)
        coordinates[(latitude, longitude)].add(track)
        content = (utc(time), canonical(latitude), canonical(longitude))
        contents.append(content)
        within_track_contents.add((track, content))

    gaps = {"car": [], "bus": []}
    nonincreasing = {"equal": 0, "decreasing": 0}
    windows = defaultdict(list)
    zero_spans = shorter_summary = 0
    for track, times in by_track.items():
        device, mode, duration = tracks[track]
        for first, second in zip(times, times[1:]):
            gap = int((second - first).total_seconds())
            gaps[mode].append(gap)
            if gap <= 0:
                nonincreasing["equal" if gap == 0 else "decreasing"] += 1
        start, end = min(times), max(times)
        span = int((end - start).total_seconds())
        zero_spans += span == 0
        shorter_summary += duration * 60 < span
        windows[device].append((start, end))

    # ponytail: pairwise within-device checks suit this 163-track edition.
    # Use an existing interval index only if a larger admitted edition needs it.
    overlaps = sum(max(first[0], second[0]) < min(first[1], second[1])
                   for visits in windows.values() for index, first in enumerate(visits)
                   for second in visits[index + 1:])
    track_contents = defaultdict(list)
    for track, content in within_track_contents:
        track_contents[track].append(content)
    signatures = [tuple(sorted(values)) for values in track_contents.values()]
    all_times = [time for times in by_track.values() for time in times]
    fingerprint = hashlib.sha256(
        json.dumps(sorted(set(contents)), separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "source_family": "UCI-GoTrack-354",
        "assessment_status": "source_qualification_only",
        "tracks": len(tracks), "points": len(point_ids),
        "declared_devices": len(devices),
        "devices_with_repeated_tracks": sum(count > 1 for count in devices.values()),
        "track_modes": {mode: modes[mode] for mode in ("car", "bus")},
        "tracks_without_points": len(set(tracks) - set(by_track)),
        "recorded_fix_interval_utc": [utc(min(all_times)), utc(max(all_times))],
        "source_timezone": "GMT-3 (fixed UTC-03:00, per UCI)",
        "fix_gaps_seconds": {mode: gap_summary(values) for mode, values in gaps.items()},
        "nominal_sampling_seconds": {"car": 5, "bus": 10},
        "nonincreasing_native_order_steps": nonincreasing,
        "zero_fix_span_tracks": zero_spans,
        "same_device_overlapping_track_pairs": overlaps,
        "repeated_fix_contents_within_track": len(contents) - len(within_track_contents),
        "repeated_fix_contents_ignoring_identifiers": len(contents) - len(set(contents)),
        "repeated_track_contents_ignoring_identifiers": len(signatures) - len(set(signatures)),
        "coordinate_locations_shared_by_tracks": sum(len(owners) > 1 for owners in coordinates.values()),
        "measurement_content_sha256": fingerprint,
        "content_identity_scope": "unique recorded time and coordinate values; omits relabelled identifiers, not a proof of independence",
        "summary_time_units": {
            "declared_unit": "minutes", "speed_unit": "km/h", "distance_unit": "km",
            "absolute_tolerance_km": str(TOLERANCE_KM),
            "documented_minutes_match_distance": minute_matches,
            "unscaled_speed_time_matches_distance": unscaled_matches,
            "documented_minutes_shorter_than_fix_span": shorter_summary,
            "inferred_unit": None, "correction_applied": False,
        },
        "limitations": [
            "Recorded first and last GPS fixes are not verified journey departure and arrival.",
            "Positional accuracy, CRS and source-specific consent or waiver remain unqualified.",
            "Aracaju measurements are outside the current Far North Queensland routing support.",
            "No spatial or temporal holdout is admitted; distinct labels do not establish independence.",
            "The summaries and GPS rows share one observation family and are not separate validation samples.",
        ],
        "independent_reference_journeys": None,
        "holdout_admitted": False, "fit_authorised": False,
        "heldout_accuracy": None, "baseline_comparison": None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--sources", type=Path)
    args = parser.parse_args(argv)
    try:
        require(args.offline and args.sources is not None, "offline sources required")
        result = assess(*read_sources(args.sources))
    except (OSError, ValueError, csv.Error, InvalidOperation):
        print("GoTrack qualification refused: invalid or changed source input", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
