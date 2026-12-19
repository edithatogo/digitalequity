# SPDX-License-Identifier: Apache-2.0
"""Offline, edition-specific review of 13 unresolved June 2019 MBSP identities.

Review only. Never rewrites the claims, assigns a service interval or treats a
current place boundary as a historical coverage area. External row output only.
"""

import argparse
import math
import re
import subprocess
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import intervention_history as history
from tools import operating_observations as prior
from tools.coastal_support import validate_rings
from tools.edition_bytes import read_edition

PROOF = history.ROOT / "conductor/verification/track-08-20261219"
LOCK = "7f02c24d3f898afd4fa01db71052d27b9057d3f7c3d4ce6fe2fd407fe0db7383"
PREVIOUS = "d9db189a255a81d9166cdfa5aa74e200b71536fd3d21576a3a952a2d87f43164"
TIMING = "d225f7079adc71ba946d8c6265b6d37cf844ae8cb16e9848266ff22a6b4419e6"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load_sources(directory):
    lock = history.document(history.checked_read(PROOF / "identity/sources.json", LOCK))
    return {
        s["path"]: read_edition(directory / s["path"], s["bytes"], s["sha256"]) for s in lock["sources"]
    }


def complete(data, ids, count):
    rows = data["features"]
    keys = [f["attributes"]["objectid"] for f in rows]
    require(
        all(not query.get("exceededTransferLimit") for query in (data, ids, count))
        and type(count["count"]) is int
        and all(type(k) is int for k in keys + ids["objectIds"])
        and keys == ids["objectIds"]
        and len(set(keys)) == len(keys) == count["count"],
        "incomplete locality query",
    )
    return rows


def inside(point, ring):
    """Ray crossing for this edition's single rings. Decline points on an edge."""
    validate_rings([ring], esri=False)
    return _inside_validated(point, ring)


def _inside_validated(point, ring):
    x, y = point
    result = False
    for (u, v), (a, b) in pairwise(ring):
        require(all(map(math.isfinite, (x, y, u, v, a, b))), "invalid point")
        dx, dy = a - u, b - v
        require(dx != 0 or dy != 0, "repeated vertex")
        t = min(1, max(0, ((x - u) * dx + (y - v) * dy) / (dx * dx + dy * dy)))
        require(math.hypot(x - u - t * dx, y - v - t * dy) > 1e-8, "point on or near boundary")
        if (v > y) != (b > y) and x < u + (y - v) * dx / dy:
            result = not result
    return result


def require_name(names, polygon):
    area = polygon["attributes"]
    official = [
        n["attributes"]
        for n in names
        if n["attributes"]["type"] == "LOCB" and n["attributes"]["place_name"] == area["locality"]
    ]
    require(len(official) == 1, "unknown or ambiguous bounded locality")
    entry = official[0]
    require(
        entry["lga_name"] == area["lga"]
        and entry["currency"] == entry["status"] == "Y"
        and type(entry["gazetted_date"]) is int
        and 0 < entry["gazetted_date"] < 1559347200000,
        "unverified locality name before June 2019",
    )


def geographic_check(inputs, inventory):
    docs = {k.removesuffix(".json"): history.document(v) for k, v in inputs.items() if k.endswith(".json")}
    for terms, layer, title in (
        ("qld-locality-terms", "layer", "Locality"),
        ("qld-names-terms", "qld-geography", "Place name gazetteer"),
    ):
        require(
            docs[terms]["result"]["license_id"] == "CC-BY-4.0" and docs[layer]["name"] == title,
            "unverified Queensland layer",
        )
    polygons = complete(docs["localities"], docs["locality-ids"], docs["locality-count"])
    names = complete(docs["qld-placenames"], docs["qld-name-ids"], docs["qld-name-count"])
    require(
        len(names) == 12
        and len(polygons) == 6
        and inventory["spatialReference"]
        == docs["localities"]["spatialReference"]
        == {"wkid": 4326, "latestWkid": 4326},
        "unexpected geography or datum",
    )
    matched = {}
    for polygon in polygons:
        require_name(names, polygon)
        name = polygon["attributes"]["locality"]
        rings = polygon["geometry"]["rings"]
        require(len(rings) == 1 and name not in matched, "ambiguous polygon or multipart boundary")
        # Check topology once per locality before testing every candidate point.
        validate_rings(rings, esri=False)
        matched[name] = [
            f["attributes"]["MBSP_ID"]
            for f in inventory["features"]
            if _inside_validated((f["geometry"]["x"], f["geometry"]["y"]), rings[0])
        ]
    require(
        matched
        == {
            "Cooktown": ["MBSP2-QLD-036"],
            "Goldsborough": ["MBSP-QLD-034"],
            "Cape Tribulation": ["MBSP2-QLD-019", "MBSPPL-QLD-10"],
            "Daintree": [],
            "Speewah": ["MBSP-QLD-059"],
            "Forsayth": ["MBSP-QLD-031"],
        },
        "unreviewed programme geography",
    )
    require(
        [
            (f["attributes"]["place_name"], f["attributes"]["type"])
            for f in names
            if f["attributes"]["place_name"] in {"Forsyth", "Speerwah"}
        ]
        == [("Forsyth", "PRSH")],
        "disputed names need review",
    )
    return matched


def pages(data, first, last):
    result = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", "-f", str(first), "-l", str(last), "-", "-"],
        input=data,
        capture_output=True,
        check=True,
        timeout=30,
    )
    body = result.stdout.decode().split("\f")
    require(
        not result.stderr and body.pop() == "" and len(body) == last - first + 1, "incomplete or noisy PDF"
    )
    return {
        first + i: "\n".join(" ".join(s.split()) for s in text.splitlines() if s.strip())
        for i, text in enumerate(body)
    }


def review_awards(published, senate, faq):
    awards = re.findall(
        r"^(.+?) (NSW|ACT|QLD|TAS|SA|NT|VIC|WA) (Telstra|Optus|Vodafone) (.+)$", published, re.MULTILINE
    )
    queensland = [(name, carrier, kind) for name, state, carrier, kind in awards if state == "QLD"]
    require(len(awards) == 180 and len(set(queensland)) == len(queensland) == 26, "award list incomplete")
    for entry in (
        ("Eliot Falls", "Telstra", "Small Cell"),
        ("Musgrave River Rh", "Optus", "Small Cell"),
        ("Northern Peninsula Airport (Bamaga)", "Telstra", "Small Cell"),
        ("Bloomfield River State School", "Telstra", "Small Cell"),
        ("Yarrabah South", "Optus", "Macrocell"),
        ("Rossville", "Telstra", "Small Cell"),
    ):
        require(entry in queensland, "award context differs")
    require(
        "Sites with Replacements" in senate[314]
        and "cannot be built" in senate[314]
        and "\n20 Eliot Falls 4 Telstra QLD " in senate[315]
        and "\n45 Musgrave River Roadhouse 4 Optus QLD\n" in senate[317]
        and "Summary of 66 Replacement Sites" in senate[319]
        and "\n66 Yarraden 5 Telstra QLD\n" in senate[321],
        "original or alternative history differs",
    )
    require(all(faq.count(f'id="collapse-{k}">') == 1 for k in (9, 10, 11)), "ambiguous FAQ headings")
    alternatives, current = faq.split('id="collapse-9">')[1].split('id="collapse-10">')
    enhanced, without = current.split('id="collapse-11">')[0].split("no alternate coverage solutions")
    require(
        "approved as alternative sites" in alternatives
        and "<td>Yarraden (Musgrave River Roadhouse—Telstra), QLD</td>" in alternatives
        and "coverage is being enhanced" in enhanced
        and "<li>Musgrave River Roadhouse, QLD (Optus)</li>" in enhanced
        and "<p>Eliot Falls, QLD</p>" in without
        and "Eliot Falls" not in enhanced
        and "Musgrave River" not in without
        and without.count("Eliot Falls") == enhanced.count("Musgrave River") == 1,
        "alternate coverage categories differ",
    )
    return len(queensland)


def check_fragments(document, selectors, digest):
    """Bind a unique passage to each reviewed locator without redistributing the text."""
    selected = []
    for page, marker, size in selectors:
        lines = document[page].splitlines()
        starts = [i for i, line in enumerate(lines) if marker in line]
        require(len(starts) == 1, "missing or repeated reference locator")
        selected.extend(lines[starts[0] : starts[0] + size])
    require(history.digest("\n".join(selected).encode()) == digest, "changed reference context")


def references(inputs):
    report = pages(inputs["tcica.pdf"], 56, 57)
    report.update(pages(inputs["tcica.pdf"], 109, 109))
    check_fragments(
        report,
        [
            (56, "at Eliot Falls,", 1),
            (57, "at Musgrave River Roadhouse,", 1),
            (57, "at Hutchinson Street (Cooktown)", 1),
            (109, "Musgrave River stand", 1),
        ],
        "ea879cfccc50ad5459797e6eb7af895f18c954871c0fddffa0da0206ca9ec6ec",
    )
    check_fragments(
        pages(inputs["telstra2018.pdf"], 33, 40),
        [
            (33, "published by the Federal Government", 1),
            (39, "MBSP-QLD-034", 1),
            (40, "MBSP2-QLD-036", 1),
            (40, "Gulf Developmental Road, between", 3),
        ],
        "154f3032160f03987bc24e6253d955afcf7258c23bffd70fd00458e34a18f9b0",
    )
    check_fragments(
        pages(inputs["burke.pdf"], 49, 49),
        [(49, "Gulf Development Road Mobile", 3)],
        "0b445459321cce1878b7111a3ea7072d5a385c7f2eed4e7da4744746f6a15dcf",
    )
    rcp = pages(inputs["rcp.pdf"], 68, 68)[68]
    require(
        "Regional Connectivity Program Round 3" in rcp
        and "Telstra Limited Yarrabah South Mobile Voice & Yarrabah QLD" in rcp,
        "different-programme comparison missing",
    )
    return review_awards(
        "\n".join(pages(inputs["round4.pdf"], 1, 6).values()),
        pages(inputs["senate.pdf"], 314, 321),
        inputs["faq.html"].decode(),
    )


def match(sites, location, group, provider, lga, *, regional=True):
    hits = [
        r
        for r in sites
        if (r["Location"], r["Round"], r["Grantee"], r["State"])
        == (location, f"Round {group}", provider, "QLD")
    ]
    require(
        len(hits) == 1 and hits[0]["LGA"] == lga and (lga in history.FNQ_LGAS) == regional,
        "ambiguous programme membership or wrong scope",
    )
    return hits[0]["MBSP_ID"]


def candidates(sites, areas):
    # Do not assign an alternative site or a nearby operator to a historical claim.
    require(
        not any(re.match(r"^(Eliot Falls|Musgrave River)\b", s["Location"]) for s in sites),
        "historical awards reappeared",
    )
    require(
        match(sites, "Yarraden", 5, "Telstra", "Cook") == "MBSP5-QLD-042"
        and match(sites, "Northern Peninsula Airport (Bamaga)", 4, "Telstra", "Torres") == "MBSP4-QLD-023"
        and match(sites, "Yarrabah South", 4, "Optus", "Yarrabah") == "MBSP4-QLD-026",
        "replacement, airport or programme mismatch",
    )
    result = {
        "Cooktown": match(sites, "Hutchinson Street", 2, "Telstra", "Cook"),
        "Goldsborough": match(sites, "Goldsborough Valley", 1, "Telstra", "Cairns"),
        "Between Croydon and Georgetown": match(
            sites,
            "Gulf Developmental Road, between Georgetown and Croydon",
            1,
            "Telstra",
            "Etheridge",
            regional=False,
        ),
    }
    require(
        all(areas[k] == [result[k]] for k in ("Cooktown", "Goldsborough"))
        and result["Between Croydon and Georgetown"] == "MBSP-QLD-037",
        "candidate conflicts with location",
    )
    return result


# Explicit historical adjudications only. No name similarity or generalised alias matching.
CASES = {
    "Cooktown": "street_locality_corroborated",
    "Goldsborough": "spatial_candidate_only",
    "Between Croydon and Georgetown": "corroborated_corridor_outside_selection",
    "Long Pocket": "exact_outside_selection",
    "Forsyth": "parish_spelling_unresolved",
    "Speerwah": "spelling_unresolved",
    "Daintree": "two_places_combined",
    "Bloomfield River": "different_round",
    "Northern Peninsular Airport": "airport_carrier_disagreement",
    "Whyanbeel": "carrier_disagreement",
    "Pawngilly": "carrier_disagreement",
    "Musgrave River": "historical_award_not_built",
    "Eliot Falls": "historical_award_not_built",
}


LINKS = {
    "Cooktown": ("Round 2", "MBSP2-QLD-036"),
    "Goldsborough": ("Round 1", "MBSP-QLD-034"),
    "Between Croydon and Georgetown": ("Round 1", "MBSP-QLD-037"),
}


def classify(unresolved, links):
    result, seen = [], set()
    for row in unresolved:
        key = row["location"]
        require(
            key in CASES and key not in seen and row["regional_site"] is None,
            "unexpected historical identity",
        )
        seen.add(key)
        if key in ("Eliot Falls", "Musgrave River"):
            expected = ("Telstra", "operational") if key == "Eliot Falls" else ("Optus", "not operational")
            require(
                row["round_name"] == "Round 4" and (row["carrier"], row["status"]) == expected,
                "wrong award or observation",
            )
        if key in LINKS:
            require(
                (row["round_name"], links.get(key)) == LINKS[key]
                and row["carrier"] == "Telstra"
                and row["status"] == "operational"
                and row["identity"] == "no_same_round_location",
                "unsupported assignment",
            )
        else:
            require(key not in links, "unsupported assignment")
        result.append(
            {
                "native_label": key,
                "disposition": CASES[key],
                "current_candidate": links.get(key),
                "reported_operation_conflicts_with_award_history": key == "Eliot Falls",
                "source_observation_before": row.get("operating_before"),
                "funded_asset_operating_before": None,
                "eligible_control": False,
            }
        )
    return result


def replay(root):
    timing = history.document(
        history.checked_read(PROOF.parent / "track-08-20261218/timing-execution.json", TIMING)
    )
    receipt = history.document(history.checked_read(PROOF / "reconciliation.json", PREVIOUS))
    source = receipt["source_sha256"]
    summary, payload = prior.replay(root, source["fnq_receipt"], source["national_receipt"], False)
    require(
        summary == {k: v for k, v in receipt.items() if k not in ("on_air_review", "programme_changes")},
        "frozen reconciliation changed",
    )
    require(
        history.digest(history.json_bytes(payload)) == receipt["observations_sha256"],
        "unreviewed observations supplied",
    )
    history.checked_read(root / "infra-terms.html", prior.FOI_TERMS_SHA)
    inputs = load_sources(root / "public-identity")
    data = history.document(history.checked_read(root / "fnq/features_before.json", prior.FEATURES["fnq"]))
    sites = [r["attributes"] for r in data["features"]]
    areas = geographic_check(inputs, data)
    original = references(inputs)
    review = classify([r for r in payload["rows"] if r["identity"] != "regional"], candidates(sites, areas))
    require(
        len(review) == len(CASES) == timing["counts"]["unresolved_identity_claims"]
        and timing["counts"]["unique_adjudicated_sites"] == summary["identities"]["regional"],
        "incomplete adjudication",
    )
    return {
        "scope": "identity_review_only",
        "source_lock_sha256": LOCK,
        "prior_reconciliation_sha256": PREVIOUS,
        "unresolved_reviewed": len(review),
        "dispositions": dict(Counter(v["disposition"] for v in review)),
        "original_round_4_queensland": original,
        "current_round_4_queensland": sum(s["Round"] == "Round 4" for s in sites),
        "source_upper_bounds_not_transferred": sum(
            r["source_observation_before"] is not None for r in review
        ),
        "reported_operation_conflicts": sum(
            v["reported_operation_conflicts_with_award_history"] for v in review
        ),
        "prior_regional_matches": summary["identities"]["regional"],
        "prior_upper_bounds": summary["regional_upper_bounds"],
        "new_admitted_sites": 0,
        "first_service_intervals": 0,
        "controls": 0,
        "effect": None,
        "rows_sha256": history.digest(history.json_bytes(review)),
    }, review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--rows", type=Path)
    args = parser.parse_args()
    try:
        summary, rows = replay(args.sources)
        if args.rows:
            history._write_output(args.rows, rows)
        sys.stdout.buffer.write(history.json_bytes(summary))
    except (ValueError, OSError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
