# SPDX-License-Identifier: Apache-2.0
"""Offline, within-gauge replay of the frozen Jasper and comparison windows."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import zlib
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import StringIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dea_water import JsonSnapshot
from qld_snapshots import HERE, reviewed, snapshot
from source_readiness import sha256, strict_json

LOCK = "988f160ab2e4b041ca4a6d53c5cf9044ffc630291fa8785823b951f033b491e9"


def stations(data, prefixes):
    rows = csv.reader(StringIO(data.decode("ascii")))
    if next(rows)[:2] != ["STATION", "STNAME"]:
        raise ValueError("unknown station inventory")
    selected = {}
    for row in rows:
        if row and row[0].startswith(tuple(prefixes)):
            if (
                not re.fullmatch("[0-9]{6}[A-Z]", row[0])
                or row[0] in selected
                or len(row) < 2
                or not row[1].strip()
            ):
                raise ValueError("ambiguous station identity")
            selected[row[0]] = row[1]
    if not selected:
        raise ValueError("empty station inventory")
    return selected


def read_stage(data, site, kind, days):
    """Keep exact local timestamps, including multiple point records within a day."""
    width, names = {"dm": (5, ["", "Min", "Qual", "Max", "Qual"]), "ps": (3, ["", "Point", "Qual"])}[kind]
    rows = csv.reader(StringIO(data.decode("ascii")))
    columns = [
        ["Time", site, "", site, ""],
        ["and", "100.00", "", "100.00", ""],
        ["Date", "Level (Metres)", "", "Level (Metres)", ""],
        names,
    ]
    if any(next(rows)[:width] != expected[:width] for expected in columns):
        raise ValueError("expected named stage and quality columns for the selected site")
    targets = {d.strftime("%d/%m/%Y"): d for d in days}
    kept, seen = defaultdict(list), set()
    for row in rows:
        if not row or row[0][:10] not in targets:
            continue
        timestamp = datetime.strptime(row[0], "%d/%m/%Y %H:%M:%S")
        if timestamp in seen or len(row) < width or kind == "dm" and row[0][10:] != " 00:00:00":
            raise ValueError("ambiguous date or truncated record")
        seen.add(timestamp)
        raw, quality = (s.strip() for s in row[width - 2 : width])
        if (
            raw
            and not re.fullmatch(r"-?[0-9]+\.[0-9]{3}", raw)
            or not re.fullmatch("[0-9]{1,3}", quality)
            or int(quality) > 255
        ):
            raise ValueError("bad stage or quality code")
        mm = int(Decimal(raw) * 1000) if raw else None
        kept[timestamp.date()].append((timestamp.time().isoformat(), mm, int(quality)))
    return kept


def pair(daily, points, base, event, accepted):
    """A complete daily pair is mandatory. Point records only check the product."""
    windows = {"base": base, "event": event}
    result = {"difference_mm": None}
    values = {}
    for label, days in windows.items():
        entries = [(d, mm, q) for d in days for _, mm, q in daily.get(d, [])]
        good = {d: mm for d, mm, q in entries if q in accepted and mm is not None}
        values[label] = good
        result[label] = {
            "covered_days": len(good),
            "absent_days": len(days) - len(entries),
            "blank_days": sum(mm is None for _, mm, _ in entries),
            "quality_codes": dict(Counter(str(q) for _, _, q in entries)),
            "peak_days": [],
            "peak_mm": None,
            "point_check": None,
        }
    if any(len(values[k]) != len(days) for k, days in windows.items()):
        return result
    for label, days in windows.items():
        peak = max(values[label].values())
        result[label].update(
            peak_mm=peak, peak_days=[d.isoformat() for d in days if values[label][d] == peak]
        )
        samples = [
            (d, t, mm) for d in days for t, mm, q in points.get(d, []) if mm is not None and q in accepted
        ]
        if {d for d, _, _ in samples} == set(days):
            highest = max(mm for _, _, mm in samples)
            result[label]["point_check"] = {
                "qualified_records": len(samples),
                "peak_mm": highest,
                "same_peak": highest == peak,
                "first_peak_aest": min(f"{d}T{t}+10:00" for d, t, mm in samples if mm == highest),
                "peak_records": sum(mm == highest for _, _, mm in samples),
            }
    result["difference_mm"] = result["event"]["peak_mm"] - result["base"]["peak_mm"]
    return result


def extract(stream, archive, name):
    """The release uses Deflate64. Read a bounded, exact CSV without extraction to disk."""
    if not re.fullmatch(r"[0-9]{6}[a-z]\.(dm|ps)\.csv", name):
        raise ValueError("unexpected station member")
    if name not in archive.namelist():
        return None
    info = archive.getinfo(name)
    if (
        archive.namelist().count(name) != 1
        or info.compress_type != 9
        or not 0 < info.file_size < 16_000_000
        or info.flag_bits & 1
    ):
        raise ValueError("unreviewed archive member")
    fd = stream.fileno()
    data = subprocess.check_output(
        ["/usr/bin/unzip", "-p", f"/dev/fd/{fd}", name], pass_fds=(fd,), env={}, timeout=45
    )
    if len(data) != info.file_size or zlib.crc32(data) != info.CRC:
        raise ValueError("incomplete archived stage data")
    return data


def replay(root):
    lock, entries = reviewed(root, "hydro", LOCK)
    fixed = JsonSnapshot((HERE / "protocol.json").read_bytes())
    if fixed.digest != lock["protocol_sha256"]:
        raise ValueError("unreviewed gauge protocol")
    plan = strict_json(fixed)
    upstream = plan["upstream"]
    if sha256(HERE.parents[2] / upstream["protocol"]) != upstream["sha256"]:
        raise ValueError("upstream observation windows changed")
    names = stations(snapshot(root, entries["stations"]), plan["prefixes"])
    quality = dict(csv.reader(StringIO(snapshot(root, entries["quality"]).decode("ascii"))))
    if (
        len(names) != 21
        or quality.get("10") != "Good"
        or quality.get("20") != "Fair"
        or quality.get("60", "").strip() != "Estimate"
    ):
        raise ValueError("unexpected gauge inventory or quality codebook")

    def window(field):
        start, end = map(date.fromisoformat, plan[field])
        return tuple(start + timedelta(days=i) for i in range((end - start).days + 1))

    base, event = window("comparison_local_inclusive"), window("event_local_inclusive")
    records, members = {}, {}
    with (root / entries["surface"]["path"]).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != entries["surface"]["sha256"]:
            raise ValueError("changed gauge archive")
        with ZipFile(stream) as archive:
            for site, name in sorted(names.items()):
                series = {}
                for kind in ("dm", "ps"):
                    member = f"{site.lower()}.{kind}.csv"
                    data = extract(stream, archive, member)
                    members[member] = hashlib.sha256(data).hexdigest() if data is not None else None
                    series[kind] = read_stage(data, site, kind, base + event) if data is not None else {}
                records[site] = {"name": name}
                for rule in ("primary", "sensitivity"):
                    records[site][rule] = pair(
                        series["dm"], series["ps"], base, event, set(plan[f"{rule}_quality_codes"])
                    )
    summary = {}
    for rule in ("primary", "sensitivity"):
        complete = [r[rule] for r in records.values() if r[rule]["difference_mm"] is not None]
        points = [r[k]["point_check"] for r in complete for k in ("base", "event")]
        summary[rule] = {
            "paired_stations": len(complete),
            "incomplete_stations": len(names) - len(complete),
            "higher": sum(r["difference_mm"] > 0 for r in complete),
            "lower": sum(r["difference_mm"] < 0 for r in complete),
            "equal": sum(r["difference_mm"] == 0 for r in complete),
            "point_check_windows": sum(p is not None for p in points),
            "point_disagreements": sum(p is not None and not p["same_peak"] for p in points),
        }
    return {
        "source_lock_sha256": LOCK,
        "protocol_sha256": fixed.digest,
        "member_sha256": members,
        "listed_stations": len(names),
        "days_per_station": len(base + event),
        "summary": summary,
        "records": records,
        "units": "millimetres of gauge height at each station",
        "flood_area": None,
        "road_status": None,
        "service_disruption": None,
        "reliability": None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.source_root), sort_keys=True, indent=2, allow_nan=False))
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        BadZipFile,
        StopIteration,
        csv.Error,
        subprocess.SubprocessError,
    ) as exc:
        parser.error(str(exc))
