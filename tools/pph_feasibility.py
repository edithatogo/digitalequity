# SPDX-License-Identifier: Apache-2.0
"""Offline Track 11 study screen, using exact AIHW editions and ABS correspondences.

The optional row-level JSON remains outside the repository. Only descriptive
cost averages and separate historical periods are produced. There is no pooled
hospital series, assignment, causal effect, utility or programme valuation.
"""

import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
import re
import sys

if __package__:
    from . import intervention_history, pph_costs, pph_history, study_calendar
    from .edition_bytes import read_edition
    from .source_readiness import study_readiness
else:
    import intervention_history
    import pph_costs
    import pph_history
    import study_calendar
    from edition_bytes import read_edition
    from source_readiness import study_readiness


PROTOCOL = "conductor/protocols/continuation-20261218-study-readiness.json"
CURRENT = pph_history.health_descriptive.SOURCES["pph"]
PINS = {
    "p1516.xlsx": (2_369_459, "cc565a137b2cd7c9ac01c9e0ad33f0b8e4fe36fb82fe17d47ae6bbf2d0f020e6"),
    "m1516.pdf": (206_125, "25eeba54c97571eb2b634f490f7ae2658f785711c91bfd565d1c2a78d701c1fb"),
    "p2018.xlsx": (6_908_660, "ccbaca330349807aa15f5de50a26548d2b27734a79b634d7c3a92a32c33fb95f"),
    "m2018.pdf": (1_991_870, "874660483dec93d082012327551b35d04715a7c781a677ea876ec3b1503500c4"),
    "pph.zip": (CURRENT["zip_bytes"], CURRENT["zip_sha256"]),
    "m2024.pdf": (1_503_194, "da31d930a19dc8e5ec38cdb31015b1b86f564a6760cb97bedf7b8d16c49c3886"),
    "cost.xlsx": (35_759_187, "e7830b22be1b88877e4f23fc24a8c039a89099443cfd6b2566a4224831fbc6d4"),
    "cost.pdf": (1_888_456, "14642feb1b21ff2537832822f9912b26b7a983beb9307c0736e33294594bf2fd"),
    "copyright.html": (111_559, "292fe28bec8158c1ab11d0056cb982f83b3a409a6f507f18bb5d726ffcbefff8"),
    "correspondence.csv": (21_955, "70b1df58c038531dea07996ddd2fc16e91596e0ffe988b44ad6bf23956118a70"),
    "abs2016.html": (145_131, "21394ed2d5c75490789294aa2b671a831fa90c90447ab8d66805c6f0e428bf9c"),
    "pharmacy-statement.html": (46_580, "1b05d6d69ea29b26e871a6c3915ec34bbb1cdef416d4a1d2f2fff7c2c93774b9"),
    "vecs-statement.html": (43_222, "561de6d59c535c0388ef06b04fdb4e82d185c319650381f03ea1039fdc999167"),
    "qld-copyright.html": (183_865, "4240d81b4f4b6b04d886799fae7cdc9083cc719a01a5946f6478400cea8f8b73"),
    "abs-terms.html": (98_540, "c48f2d7923489275efefa7ce6768c6847c93ee79d6516f8af1f0ef785327e575"),
}


def service_context(originals):
    """Screen publication dates only. No assumption of local commencement or absence."""
    result = {}
    for service, source in (
        ("pharmacy_pilot", "pharmacy-statement.html"),
        ("virtual_emergency_care", "vecs-statement.html"),
    ):
        times = re.findall(r'"datePublished"\s*:\s*"([^"]+)"', originals[source].decode("utf-8"))
        if len(times) != 1 or not times[0].endswith("Z"):
            raise ValueError("expected one UTC publication time in " + source)
        published = datetime.fromisoformat(times[0]).astimezone(timezone(timedelta(hours=10))).date()
        fy = study_calendar.financial_year(published.year - int(published.month < 7))
        result[service] = {
            "source": source, "publication_date": published.isoformat(), "publication_fy": fy,
            "publication_in_HPF76": fy in pph_history.YEARS["HPF76"],
            "local_start": None, "exposure_assigned": False,
            "overlap_with_local_service_use": "unknown",
        }
    return result


def prior_protocol():
    return intervention_history.document(intervention_history.checked_read(
        study_calendar.ROOT / PROTOCOL, study_calendar.PINS[PROTOCOL]))


def readiness(protocol):
    """Supplement a copy. These observations cannot pass any causal or economic gate."""
    current = deepcopy(protocol)
    for family, gate, explanation, sources in (
        ("causal", "pre_intervention_outcomes",
         "A historical calendar can support some candidate years. Service onset and controls remain unknown.",
         ("p1516.xlsx", "p2018.xlsx", "pph.zip")),
        ("causal", "outcome_comparability",
         "Different SA3 vintages, geography mappings and conflicting overlap values preclude simple pooling.",
         ("correspondence.csv", "m1516.pdf", "m2018.pdf", "m2024.pdf")),
        ("economic", "resource_quantities",
         "Aggregate hospital episodes and bed days do not establish incremental intervention quantities.",
         ("cost.xlsx",)),
        ("economic", "unit_costs_and_price_year",
         "Average inpatient spending at 2023-24 prices is not a transferable local or marginal intervention cost.",
         ("cost.xlsx", "cost.pdf")),
    ):
        current[family][gate] = {"status": "insufficient", "reason": explanation,
                                "evidence": [{"reference": s, "sha256": PINS[s][1]} for s in sources]}
    return study_readiness(current)


def replay(root, current_archive):
    baseline = study_calendar.decide(*study_calendar.inputs())
    upper = date.fromisoformat(baseline["upper_exclusive"])
    originals = {name: read_edition(current_archive if name == "pph.zip" else root / name, size, sha)
                 for name, (size, sha) in PINS.items()}
    panels = {"HPF37": pph_history.read_legacy("HPF37", originals["p1516.xlsx"]),
              "HPF50": pph_history.read_legacy("HPF50", originals["p2018.xlsx"])}
    panels["HPF76"], national = pph_history.read_current(originals["pph.zip"])
    support = {name: pph_history.panel_screen(name, rows, upper) for name, rows in panels.items()}
    correspondence = pph_history.read_geography(originals["correspondence.csv"])
    costs = pph_costs.read_costs(originals["cost.xlsx"])
    payload = {"sa3_total_pph_by_release": panels, "hospital_costs_aud_2023_24": costs,
               "HPF76_national_episode_counts": national}
    summary = {
        "format": "pph_feasibility_v1", "edition_sha256": {n: p[1] for n, p in PINS.items()},
        "study_inputs_sha256": study_calendar.PINS,
        "rows_sha256": intervention_history.digest(intervention_history.json_bytes(payload)),
        "upper_exclusive": upper.isoformat(), "upper_bound_only_sites": baseline["upper_bound_only"],
        "required_pre": study_calendar.MIN_PRE, "required_post_including_onset": study_calendar.MIN_POST,
        "count_calendar_by_release": support, "geography_2016_to_2021": correspondence,
        "same_code_year_comparisons": {f"{a}_{b}": pph_history.overlap(panels[a], panels[b])
                                       for a, b in (("HPF37", "HPF50"), ("HPF50", "HPF76"))},
        "concurrent_service_review": service_context(originals),
        "historical_series_pooled": False, "exposure_assigned": False,
        "cost_evidence": pph_costs.describe_costs(costs, national),
        "study": readiness(prior_protocol()),
    }
    return summary, payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--current-pph", type=Path, help="existing public HPF76 archive, defaults to sources/pph.zip")
    parser.add_argument("--rows", type=Path, help="new external JSON file for restricted local review")
    args = parser.parse_args()
    summary, payload = replay(args.sources, args.current_pph or args.sources / "pph.zip")
    if args.rows:
        intervention_history._write_output(args.rows, payload)
    sys.stdout.buffer.write(intervention_history.json_bytes(summary))


if __name__ == "__main__":
    main()
