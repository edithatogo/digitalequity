# SPDX-License-Identifier: Apache-2.0
"""Test proposed release and join keys for one public audit export, offline."""

import argparse
import csv
import hashlib
import io
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import mobile_audit
from tools.edition_bytes import read_edition

LEDGER = (Path(__file__).resolve().parents[1] /
          "conductor/verification/track-07-20261219/vintages/sources.json")
REVIEW = "688136e61b9fe5ed936423f3f389ae9d847c4be8011eea6f5e7993f596a575c1"


def record(path=LEDGER):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REVIEW:
        raise ValueError("unreviewed chronology")
    return json.loads(raw)


def years(month, notes):
    """Return log witnesses only. A singleton is insufficient for attribution."""
    return {row["year"] for row in notes["viewer"]["collection_windows"]
            if row["months"][0] <= month <= row["months"][1]}


def conflicts(groups):
    return {"groups": len(groups),
            "prediction_disagreements": sum(len(values) > 1 for values in groups.values())}


def diagnose(raw, notes):
    """Use exact strings. Test field dependencies without selecting a preferred row."""
    meta = mobile_audit.check_structure(raw)
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    by_shape, by_tile, joint, shapes = (defaultdict(set) for _ in range(4))
    without_feedback = defaultdict(set)
    non_id = set()
    export = date.fromisoformat(notes["csv_published"])
    deadline = date.fromisoformat(notes["map_publication_deadline"])
    migration = date.fromisoformat(notes["viewer"]["migration_logged"])
    overlaps = earlier = future = labelled = contradictions = 0
    for row in rows:
        stamp = date(*(int(row[field]) for field in ("Year", "Month", "Day")))
        if stamp > export:
            raise ValueError("post-publication field date")
        month = stamp.isoformat()[:7]
        overlaps += len(years(month, notes)) > 1
        earlier += stamp < deadline
        batch = row["Batch Item"]
        # This tests a proposed interpretation of the prefix, not its meaning.
        prefix = date(int(batch[:4]), int(batch[4:6]), 1)
        future += month > prefix.isoformat()[:7]
        labelled += "-y2b" in batch
        prediction = row["MNO Predicted Coverage"]
        contradictions += (row["MNO Feedback on non-alignment"] == "Coverage not found"
                           and prediction == "No MNO claimed coverage")
        non_id.add(tuple(value for key, value in row.items() if key != "fid"))
        common = (row["MNO"], row["State"], row["LGA"], row["Audit Data"],
                  row["MNO Feedback on non-alignment"], row["Further Details"], stamp, batch)
        by_shape[common, row["WKT"]].add(prediction)
        by_tile[common, row["Tile Id"]].add(prediction)
        joint[common, row["WKT"], row["Tile Id"]].add(prediction)
        # Feedback and audit labels must not partition candidate support before
        # checking predictions. Neither this key nor the historical keys prove
        # that records are repeated, independent or share a map edition.
        support = (row["MNO"], row["State"], row["LGA"], stamp, batch,
                   row["WKT"], row["Tile Id"])
        without_feedback[support].add(prediction)
        shapes[row["MNO"], row["Tile Id"]].add(row["WKT"])
    return {
        "records": meta["records"],
        "same_geometry": conflicts(by_shape),
        "joint": conflicts(joint),
        "joint_without_feedback": conflicts(without_feedback),
        "same_tile": conflicts(by_tile),
        "tile_operator_multiple_shapes": sum(len(group) > 1 for group in shapes.values()),
        "excess_rows_ignoring_only_fid": meta["records"] - len(non_id),
        "feedback_contradictions": contradictions,
        "field_later_than_batch_prefix": future,
        "field_before_map_publication_deadline": earlier,
        "overlapping_display_months": overlaps,
        "y2_label": labelled,
        "export_precedes_viewer_migration": export < migration,
        "independent_observations": None,
        "map_version_for_rows": None,
        "complete_survey_frame": None,
        "analytical_admission": False,
        "redistribution": False,
    }


def replay(root):
    notes = record()
    editions = {name: read_edition(root / name, item["bytes"], item["sha256"])
                for name, item in notes["assets"].items()}
    if (notes["assets"]["csv"]["sha256"] != mobile_audit.SEPTEMBER_SHA256
            or notes["viewer"]["url"].encode() not in editions["index"]
            or b"Date published: 18 September 2026" not in editions["alignment"]
            or b"12 November 2025" not in editions["alignment"]
            or b"Where identified by a CC logo" not in editions["copyright"]):
        raise ValueError("incompatible export or publisher metadata")
    return diagnose(editions["csv"], notes)


def replay_csv(path):
    """Diagnose one locked September CSV without replaying other historical snapshots.

    The result is only a structural diagnostic, not a licence, map edition,
    independent observation count, complete road frame or source admission.
    """
    notes = record()
    item = notes["assets"]["csv"]
    if item["sha256"] != mobile_audit.SEPTEMBER_SHA256:
        raise ValueError("chronology differs from the independent CSV fingerprint")
    return diagnose(read_edition(path, item["bytes"], item["sha256"]), notes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument("--sources", type=Path, help="complete original historical source bundle")
    origin.add_argument("--csv", type=Path, help="individually pinned September 2026 CSV")
    args = parser.parse_args()
    try:
        result = replay(args.sources) if args.sources is not None else replay_csv(args.csv)
    except (OSError, ValueError, csv.Error):
        parser.error("public edition failed identity or structure checks")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
