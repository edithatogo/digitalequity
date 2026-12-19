# SPDX-License-Identifier: Apache-2.0
"""Replay the 2019 FNQROC table against two frozen funded inventories offline.

This reconciles identities and conflicting *observations*. The field named
Completion_Date is administrative. Neither a lower bound, an area treatment
nor an untreated control is determined here. Keep row files outside Git.
"""

import argparse
import datetime as dt
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from . import intervention_history as history
    from .edition_bytes import read_edition
else:
    import intervention_history as history
    from edition_bytes import read_edition


REPORT_SHA = "50c5b6e18907f292a2bf68b7d504d36558e95c0a4944113062d49a2bea65bde5"
TERMS_SHA = "169d554110e4c11ba28f876f89f17bff55360d886e9c145bf00ce694b36602ff"
# Pin the checked row identities as well as the source PDFs. An extractor
# can move marks between columns or dates between rows without changing counts.
REVIEWED_FNQ = "6755b3286841529861bffc47ee8891bc876cb73e7a5fab9812876a47cf4fffad"
REVIEWED_ON_AIR = "3d0f25c3051a2a44dcdb01debccbf66967e5ab57af94bc8bb53515aeb64f30ae"
FEATURES = {
    "fnq": "6ba99c38bf1653a34db2b05227291a0e81a4b46d31ae39762e1de2b8cd0a48d2",
    "national": "f3fb5c3442cf608d65ef3f8fb7833d9e25428b114fcb15057943f5b046a83ff3",
}
GROUPS = {"Round 1 – 11 Sites": 11, "Round 2 – 11 Sites": 11,
          "Priority Locations (Rd3) – 3 sites": 3, "Round 4 – 5 sites": 5}
STATUS = {"operational": 22, "not operational": 5, "not tested": 3}
CARRIERS = ("Telstra", "Optus", "Vodafone")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


@dataclass(frozen=True)
class Observation:
    round_name: str
    location: str
    carrier: str
    status: str


def _check_observations(rows, expected):
    if history.digest(history.json_bytes(rows)) != expected:
        raise ValueError("PDF extraction differs from reviewed observations")


def read_report(path: Path) -> str:
    raw = history.checked_read(path, REPORT_SHA)
    result = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-f", "13",
                             "-l", "14", "-", "-"], input=raw, stdout=subprocess.PIPE,
                            timeout=30, check=True)
    return result.stdout.decode("utf-8")


def parse_table(text: str) -> list[Observation]:
    """Use printed column positions, never the case or order of carrier names inferred from sites."""
    rows, groups = [], []
    header = None
    headers_seen = 0
    for line in text.splitlines():
        label = line.strip()
        if label.startswith("Location "):
            if " ".join(label.split()) != "Location Telstra Optus Vodafone Operational (as at June 2019)":
                raise ValueError("unexpected observation date or column headings")
            headers_seen += 1
            header = line
        elif label in GROUPS:
            groups.append(label)
        elif label == "Map 5: Location of MBSP sites Rounds 1 to 4 across FNQROC":
            break
        elif "\uf0fc" in line:
            if not header or not groups or line.count("\uf0fc") != 1:
                raise ValueError("missing context or multiple carrier marks")
            point = line.index("\uf0fc")
            carriers = [c for c in CARRIERS if header.index(c) <= point < header.index(c) + len(c)]
            start, stop = header.index("Telstra"), header.index("Operational")
            location, status = line[:start].strip(), line[stop:].strip().lower()
            if not location or status not in STATUS or len(carriers) != 1 or line[start:stop].strip() != "\uf0fc":
                raise ValueError("ambiguous carrier, location or status")
            rows.append(Observation(f"Round {len(groups)}", location, carriers[0], status))
    else:
        raise ValueError("observation table ending absent")
    if (headers_seen != 2 or groups != list(GROUPS)
            or Counter(r.round_name for r in rows) != {f"Round {i}": n for i, n in enumerate(GROUPS.values(), 1)}
            or Counter(r.status for r in rows) != STATUS
            or Counter(r.carrier for r in rows) != {"Telstra": 25, "Optus": 5}
            or len({(r.round_name, r.location) for r in rows}) != len(rows)):
        raise ValueError("observation table coverage or identity differs")
    return rows


def check_subset(regional_query: list, national_query: list) -> list[dict]:
    if regional_query != [row for row in national_query if row["attributes"]["State"] == "QLD"]:
        raise ValueError("state selection differs from complete national response")
    return [row["attributes"] for row in regional_query]


def _completion_relation(value: str | None) -> str:
    if value in (None, "<Null>"):
        return "unknown"
    match = re.fullmatch(r"([A-Z][a-z]{2}), ([12][0-9]{3})", value)
    if not match or match[1] not in MONTHS:
        raise ValueError("unknown completion month")
    month = (int(match[2]), MONTHS.index(match[1]) + 1)
    return "after" if month > (2019, 6) else "before" if month < (2019, 6) else "same_month"


def reconcile(claims: list[Observation], state_rows: list[dict]) -> tuple[dict, list]:
    if len({(r.round_name, r.location) for r in claims}) != len(claims):
        raise ValueError("repeated observation")
    if (len({r["MBSP_ID"] for r in state_rows}) != len(state_rows)
            or any(r["State"] != "QLD" for r in state_rows)):
        raise ValueError("duplicate site or wrong state")
    rows = []
    for claim in claims:
        candidates = [r for r in state_rows if r["Round"] == claim.round_name
                      and r["Location"] == claim.location]
        exact = [r for r in candidates if r["Grantee"] == claim.carrier]
        if len(exact) > 1:
            identity = "ambiguous"
        elif not exact:
            identity = "carrier_conflict" if candidates else "no_same_round_location"
        else:
            identity = "regional" if exact[0]["LGA"] in history.FNQ_LGAS else "outside_region"
        regional = exact[0] if identity == "regional" else None
        rows.append({**asdict(claim), "identity": identity,
                     "regional_site": regional["MBSP_ID"] if regional else None,
                     "completion_relation": _completion_relation(regional["Completion_Date"]) if regional else None,
                     "operating_before": "2019-07-01" if claim.status == "operational" else None})
    matched = [r for r in rows if r["identity"] == "regional"]
    positives = [r for r in matched if r["operating_before"]]
    summary = {
        "observations": len(rows),
        "by_status": dict(Counter(r.status for r in claims)),
        "identities": dict(Counter(r["identity"] for r in rows)),
        "regional_upper_bounds": len(positives),
        "regional_unknown_onset_without_upper_bound": len(matched) - len(positives),
        "regional_completion_after_positive": sum(r["completion_relation"] == "after" for r in positives),
        "regional_completion_before_negative": sum(
            r["status"] == "not operational" and r["completion_relation"] == "before" for r in matched),
        "first_service_intervals": 0,
        "eligible_controls": 0,
    }
    return summary, rows


# Document 04, physical pages 20–26. The system reports an on-air day
# before testing ends. This review can challenge the administrative month,
# never apply that convention to unrelated rows or infer user availability.
FOI_SHA = "198c3d48690643cbdcf461dfdd4db6d6e6f6b8b030e5c4f9fc7f98234c2af22a"
FOI_TERMS_SHA = "37f9448d69d00d3b90463b7291817238fa8b9c27bfab0d8867d3dbc8ce2a859f"


def parse_on_air(text: str) -> dict[tuple, dt.date]:
    if "site on air date due to testing phase" not in text:
        raise ValueError("testing caveat absent")
    fields = [line.strip() for line in text.splitlines() if line.strip()]
    start = fields.index("SOA ACTUAL (Completion Date)") + 1
    # The first forecast has an empty day and only a prospective quarter.
    stop = fields.index("PL Round", start)
    body = [s for s in fields[start:stop] if not re.fullmatch(r"3[1-5]|6[5-9] of 297", s)
            and not s.startswith(("FOI 24-436 - Document 04", "Released under the Freedom",
                                  "Infrastructure, Transport,"))]
    if len(body) != 19 * 8:
        raise ValueError("unexpected completed-site block")
    claims = {}
    for i in range(0, len(body), 8):
        group, location, provider, state, _, station, status, day = body[i:i + 8]
        key = group, location, provider, state, station.casefold()
        if (key in claims or group not in {"Round 4", "Round 5"} or state not in history.STATES
                or provider not in CARRIERS or status != "Complete"
                or station.casefold() not in {"macro cell", "small cell"}
                or not re.fullmatch(r"\d{1,2}/\d{1,2}/2023", day)):
            raise ValueError("malformed or repeated site, status or day in historical report")
        d, m, y = map(int, day.split("/"))
        claims[key] = dt.date(y, m, d)
    return claims


def compare_on_air(claims: dict, inventory: list[dict]) -> dict:
    comparisons = Counter()
    regional_matches = qld_matches = 0
    for key, day in claims.items():
        candidates = [r for r in inventory
                      if (r["Round"], r["Location"], r["Grantee"], r["State"],
                          (r["Base_Station_Type"] or "").casefold()) == key]
        if len(candidates) != 1:
            comparisons["no_unique_identity"] += 1
            continue
        site = candidates[0]
        if site["State"] == "QLD":
            qld_matches += 1
            regional_matches += int(site["LGA"] in history.FNQ_LGAS)
        month = site["Completion_Date"]
        if _completion_relation(month) == "unknown":
            comparisons["unknown"] += 1
        elif month == f"{MONTHS[day.month - 1]}, {day.year}":
            comparisons["agrees"] += 1
        else:
            comparisons["disagrees"] += 1
    return {"scope": "national_completed_block_only", "sites_with_reported_on_air_date": len(claims),
            "distinct_reported_dates": len(set(claims.values())),
            "comparison": dict(comparisons), "queensland_matches": qld_matches,
            "regional_matches": regional_matches,
            "admitted_for_study": 0, "status": "review_only",
            "limitations": ["on_air_may_precede_testing_completion", "analytical_permission_unresolved",
                            "first_service_unverified", "incomplete_historical_window"]}


def on_air_review(root: Path, national_rows: list[dict]) -> dict:
    history.checked_read(root / "infra-terms.html", FOI_TERMS_SHA)
    raw = read_edition(root / "foi.pdf", 22_380_771, FOI_SHA)
    rendered = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-f", "20",
                               "-l", "26", "-", "-"], input=raw, stdout=subprocess.PIPE,
                              timeout=30, check=True)
    text = rendered.stdout.decode("utf-8")
    if "media ready two weeks after" not in text:
        raise ValueError("media-readiness statement changed")
    claims = parse_on_air(text)
    _check_observations([list(key) + [day.isoformat()] for key, day in sorted(claims.items())],
                        REVIEWED_ON_AIR)
    return {"report_sha256": FOI_SHA, "terms_sha256": FOI_TERMS_SHA,
            "reviewed_days_sha256": REVIEWED_ON_AIR,
            "reported_media_readiness_lag_weeks": 2, "date_adjustments_applied": 0,
            **compare_on_air(claims, national_rows)}


VARIATION_SHA = "107eed4230d506b6509f4e651a2d4efe2b721225c2ffa35a499aeedf01987fad"


def compare_changes(removed, varied, national_rows):
    """A current inventory can be complete for its date but omit previous programme decisions."""
    if (removed["MBSP_ID"] == varied["MBSP_ID"]
            or any(r["MBSP_ID"] == removed["MBSP_ID"] for r in national_rows)):
        raise ValueError("previously removed ID present or conflated with a variation")
    matches = [r for r in national_rows if r["MBSP_ID"] == varied["MBSP_ID"]]
    if len(matches) != 1 or any(matches[0][k] != v for k, v in {
            "State": "QLD", "Round": "Round 2", "Grantee": "Telstra", "Location": varied["Location"]
    }.items()):
        raise ValueError("varied identity is absent or inconsistent")
    return {"documented_removal_absent_from_inventory": 1, "documented_variation_still_listed": 1,
            "eligible_controls": 0, "status": "review_only", "admitted_for_study": 0,
            "limits": ["analytical_permission_unresolved", "no_continuous_service_history",
                       "removal_does_not_establish_an_untreated_area"]}


def variation_review(root, national_rows):
    history.checked_read(root / "infra-terms.html", FOI_TERMS_SHA)
    raw = read_edition(root / "foi-258.pdf", 57_836_912, VARIATION_SHA)
    rendered = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-f", "40",
                               "-l", "273", "-", "-"], input=raw, stdout=subprocess.PIPE,
                              timeout=45, check=True)
    pages = rendered.stdout.decode("utf-8").split("\f")
    text = {n: " ".join(pages[n - 40].split()) for n in (40, 41, 59, 96, 273)}
    pattern = r"(?P<MBSP_ID>MBSP2-QLD-\d{3}) – (?P<Location>[A-Za-z ]+)\."
    removal = re.search(r"approval to the Site Frustration Notice " + pattern, text[59])
    change = re.search(r"Commonwealth approval for " + pattern, text[40])
    if not removal or not change:
        raise ValueError("programme change identifier or approval absent")
    # Screen the proposed variation, two approvals and later withdrawal explanation separately.
    if (f"at or near {removal['MBSP_ID']} {removal['Location']}" not in text[41]
            or f"{change['MBSP_ID']} {change['Location']} Scenario B is approved" not in text[96]
            or f"{removal['Location']} was originally funded" not in text[273]
            or "was removed from the Program" not in text[273] or "7 October 2020" not in text[273]):
        raise ValueError("historical removal and variation cross-check failed")
    return {"report_sha256": VARIATION_SHA, "terms_sha256": FOI_TERMS_SHA, "physical_pages": list(text),
            **compare_changes(removal.groupdict(), change.groupdict(), national_rows)}


def replay(root: Path, regional_sha: str, national_sha: str, review_on_air: bool,
           review_variation: bool = False) -> tuple[dict, dict]:
    source = parse_table(read_report(root / "fnqroc.pdf"))
    _check_observations([asdict(row) for row in source], REVIEWED_FNQ)
    regional = history.verify_inventory(root / "fnq", regional_sha)
    national = history.verify_inventory(root / "national", national_sha)
    expected = {"scope": "fnq", "record_count": regional["record_count"], "receipt_sha256": regional_sha}
    if (regional["scope"] != "fnq" or national["scope"] != "national"
            or national["regional_execution_evidence"] != expected):
        raise ValueError("national evidence does not bind this regional inventory")
    inventories = []
    for scope, sha in FEATURES.items():
        history.checked_read(root / scope / "terms.json", TERMS_SHA)
        raw = history.checked_read(root / scope / "features_before.json", sha)
        inventories.append(history.document(raw)["features"])
    state_rows = check_subset(*inventories)
    summary, rows = reconcile(source, state_rows)
    if review_on_air:
        summary["on_air_review"] = on_air_review(root, [r["attributes"] for r in inventories[1]])
    if review_variation:
        summary["programme_changes"] = variation_review(root, [r["attributes"] for r in inventories[1]])
    payload = {"observation_month": "2019-06", "first_service_unknown": True, "rows": rows}
    return {
        "format": "fnqroc_observation_reconciliation_v1",
        "source_sha256": {"report": REPORT_SHA, "terms": TERMS_SHA, "features": FEATURES,
                          "fnq_receipt": regional_sha, "national_receipt": national_sha},
        "inventory_sizes": {"national": national["record_count"], "queensland": len(state_rows),
                            "regional": regional["record_count"]},
        "reviewed_table_sha256": REVIEWED_FNQ,
        "observations_sha256": history.digest(history.json_bytes(payload)),
        **summary,
    }, payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--review-on-air", action="store_true")
    parser.add_argument("--review-variation", action="store_true")
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--fnq-sha256", required=True)
    parser.add_argument("--national-sha256", required=True)
    parser.add_argument("--rows", type=Path, help="optional new external JSON path")
    args = parser.parse_args()
    summary, payload = replay(args.sources, args.fnq_sha256, args.national_sha256,
                              args.review_on_air, args.review_variation)
    if args.rows:
        history._write_output(args.rows, payload)
    sys.stdout.buffer.write(history.json_bytes(summary))


if __name__ == "__main__":
    main()
