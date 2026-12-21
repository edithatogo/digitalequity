"""Check selected non-alignment identities against an independent survey frame.

Inputs are already crosswalked to Track 01's composite observation identity.
A common release, operator, mode, testing period and geographic selection must
be independently justified before comparing. This diagnostic neither parses
the publisher CSV nor computes any lengths or rates.
"""

from __future__ import annotations

IDENTITY = ("source_release_id", "source_record_id", "metric_support_id")
CATEGORIES = ("aligned", "nonaligned", "unknown")


def _index(rows: list[dict], *, classified: bool) -> dict:
    fields = set(IDENTITY) | ({"category"} if classified else set())
    if not isinstance(rows, list) or (classified and not rows):
        raise ValueError("expected non-empty audit support")
    values = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != fields:
            raise ValueError("expected canonical audit identity fields")
        key = tuple(row[k] for k in IDENTITY)
        if any(not isinstance(v, str) or not v.strip() or v != v.strip() for v in key):
            raise ValueError("invalid audit key")
        if key in values:
            raise ValueError("duplicate audit identity")
        label = row.get("category", "nonaligned")
        if label not in CATEGORIES:
            raise ValueError("unmapped survey classification")
        values[key] = label
    if len({key[0] for key in values}) > 1:
        raise ValueError("a survey frame or case list must describe one release")
    return values


def compare_support(selected: list[dict], frame: list[dict] | None = None) -> dict:
    """Count disagreements without exporting source identities or assuming alignment.

    selected contains only verified, non-aligned observation keys. An unresolved
    operator explanation is a separate question from agreement with a map.
    frame contains explicit classifications on independently surveyed support.
    An empty selection is meaningful only with a nonempty independent frame.
    """
    cases = _index(selected, classified=False)
    if not cases and frame is None:
        raise ValueError("zero selected cases require an independent survey frame")
    report = {"status": "frame_missing", "selected_count": len(cases),
              "frame_counts": None, "outside_frame": None, "unlisted_nonaligned": None,
              "conflicting_or_unresolved": None, "surveyed_metres": None,
              "outage_count": None, "analytical_admission": False}
    if frame is None:
        return report
    observations = _index(frame, classified=True)
    if cases and next(iter(cases))[0] != next(iter(observations))[0]:
        raise ValueError("selected cases and survey frame must share a source release")
    outside = len(cases.keys() - observations.keys())
    unlisted = sum(label == "nonaligned" and key not in cases
                   for key, label in observations.items())
    conflict = sum(observations[key] != "nonaligned" for key in cases.keys() & observations.keys())
    if outside or unlisted or conflict:
        status = "support_disagreement"
    elif cases.keys() == observations.keys():
        status = "identical_support_requires_origin_review"
    else:
        status = "consistent_keys_only"
    return report | {"status": status, "outside_frame": outside,
                     "unlisted_nonaligned": unlisted, "conflicting_or_unresolved": conflict,
                     "frame_counts": {label: sum(v == label for v in observations.values())
                                      for label in CATEGORIES}}
