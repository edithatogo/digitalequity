# SPDX-License-Identifier: Apache-2.0
"""Check survivorship in the public MBSP funded lists, without imputing service.

Only the pinned workbooks are supported. No tower histories or data rows are
published. Neither an omitted award nor its replacement certifies a control.
"""

import argparse
import html
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import carrier_site_editions as carrier
from tools import intervention_history as history
from tools import operating_observations as prior
from tools.edition_bytes import read_edition
from tools.mbsp_identity_review import pages, require

PROOF = history.ROOT / "conductor/verification/track-08-20261219/award-history"
LOCK = "1501355d408224cabfbd199540030a1961322eddb434569c957a8fa79ea31ab3"
# Distinct reader (openpyxl), all data fields in workbook and row order.
ROWS_SHA = "709be941ecea9b51ef18439a9e4774f098edc0b7bac106c8a38c7a371980db2e"
PREFIX = {
    "Round 1": "MBSP",
    "Round 2": "MBSP2",
    "Round 3": "MBSPPL",
    "Round 4": "MBSP4",
    "Round 5": "MBSP5",
}
BASE = ("Location", "MBSP identifier", "Applicant", "State")
KIND = "Macrocell/ \nSmall cell"
HEADERS = {
    "Round 1": (
        *BASE,
        "Electorate (2016)",
        "Local Government Area",
        "Regional Development Australia region",
    ),
    **{
        group: (*BASE, "Electorate (2016)", "LGA", "Remoteness", KIND)
        for group in ("Round 2", "Round 3", "Round 4")
    },
    "Round 5": (*BASE, KIND),
    "Round 5A": ("Proposed Solution name\n", "Applicant", "State", "Proposed Solution cell type"),
}


@dataclass(frozen=True)
class Site:
    group: str
    key: str | None
    name: str
    carrier: str
    state: str
    council: str | None
    kind: str | None = None


def sources(base, timing):
    lock = history.document(history.checked_read(PROOF / "source-lock.json", LOCK))
    records = [(base, item) for item in lock["sources"]]
    for item, root in zip(lock["previous"], (timing, timing / "public-identity"), strict=True):
        earlier = history.document(history.checked_read(PROOF / item["catalogue"], item["sha256"]))
        index = {r["path"]: r for r in earlier.get("assets", earlier.get("sources"))}
        records.extend((root, index[path]) for path in item["selection"])
    raw = {e["path"]: read_edition(folder / e["path"], e["bytes"], e["sha256"]) for folder, e in records}
    require(len(raw) == len(records), "duplicate qualified source")
    return lock["sources"][1:], raw


def cells(row, strings, number):
    """Accept contiguous shared-string cells and empty formatting cells only."""
    require(row.get("r") == str(number) and row.get("hidden", "0") == "0", "missing or hidden award row")
    values = []
    for cell in row.findall("{*}c"):
        if not len(cell) and cell.get("t") is None:
            continue
        ref = cell.findtext("{*}v", "")
        require(
            cell.get("r") == f"{chr(65 + len(values))}{number}"
            and cell.get("t") == "s"
            and len(cell) == 1
            and ref.isdecimal()
            and int(ref) < len(strings),
            "unexpected award cell or reference",
        )
        values.append(strings[int(ref)])
    return tuple(values)


def sheet(raw, group, count):
    with ZipFile(BytesIO(raw)) as book:
        values = ET.fromstring(book.read("xl/sharedStrings.xml")).findall("{*}si")
        require(
            all(len(item) == 1 and item.find("{*}t") is not None for item in values),
            "unexpected rich string",
        )
        strings = [item.findtext("{*}t") for item in values]
        rows = ET.fromstring(book.read("xl/worksheets/sheet1.xml")).findall(".//{*}row")
    table = [cells(row, strings, n) for n, row in enumerate(rows, 1)]
    title = "Priority Locations Round (PLR)" if group == "Round 3" else group
    require(
        table[:3] == [(), (f"Mobile Black Spot Program - {title} Funded Base Stations",), HEADERS[group]]
        and len(table) >= 3 + count
        and not any(table[3 + count :])
        and all(len(row) == len(HEADERS[group]) for row in table[3 : 3 + count]),
        "unexpected workbook, header or count",
    )
    return table[3 : 3 + count]


def valid(site):
    suffix = r"[0-9]{2}(?:-[AB])?" if site.group == "Round 3" else r"[0-9]{3}"
    require(
        site.group in PREFIX
        and site.state in history.STATES
        and type(site.key) is str
        and re.fullmatch(rf"{PREFIX[site.group]}-{site.state}-{suffix}", site.key),
        "unresolved award ID, state or round",
    )
    require(
        (site.group == "Round 5" and site.council is None)
        or (type(site.council) is str and site.council.strip()),
        "missing or malformed award council",
    )
    require(
        all(type(v) is str and v.strip() for v in (site.name, site.carrier)), "missing name or operator"
    )


def parse_row(group, row):
    require(
        len(row) == len(HEADERS[group]) and all(type(c) is str and c.strip() for c in row),
        "invalid award row",
    )
    kind = None if group == "Round 1" else row[-1]
    if kind is not None:
        require(
            kind in {"Macrocell", "Macro cell", "Small cell", "Small Cell"}
            or (kind == "Macrocell (4G upgrade)" and group == "Round 3"),
            "unreviewed solution type",
        )
    if group == "Round 5A":
        require(row[2] in history.STATES, "unknown proposal state")
        return Site(group, None, row[0], row[1], row[2], None, kind)
    result = Site(group, row[1], row[0], row[2], row[3], row[5] if len(row) > 5 else None, kind)
    valid(result)
    return result


def lists(items, raw):
    body = html.unescape(raw["program.html"].decode()).replace("\xa0", " ")
    tables = []
    for item in items:
        group = item["label"]
        name = "Priority Locations Round" if group == "Round 3" else group
        target = urlsplit(item["url"]).path
        require(
            body.count(f'href="{target}">{name} funded base stations ({item["records"]})') == 1,
            "award release changed",
        )
        tables.append(sheet(raw[item["path"]], group, item["records"]))
    require(history.digest(history.json_bytes(tables)) == ROWS_SHA, "award extraction differs from review")
    return {
        e["label"]: [parse_row(e["label"], row) for row in table]
        for e, table in zip(items, tables, strict=True)
    }


def keyed(sites):
    result = {}
    for row in sites:
        valid(row)
        require(row.key not in result, "duplicate award ID")
        result[row.key] = row
    return result


def compare(before, after):
    a, b = keyed(before), keyed(after)
    shared = a.keys() & b.keys()
    council = [k for k in shared if a[k].council is not None and b[k].council is not None]
    return {
        "awards": len(a),
        "inventory": len(b),
        "shared_ids": len(shared),
        "award_only_ids": len(a.keys() - b.keys()),
        "inventory_only_ids": len(b.keys() - a.keys()),
        "comparable_councils": len(council),
        "changed_labels": {
            "location": sum(a[k].name != b[k].name for k in shared),
            "operator": sum(a[k].carrier != b[k].carrier for k in shared),
            "council": sum(a[k].council != b[k].council for k in council) if council else None,
        },
    }


def regional(before, after):
    """Count selection changes on shared IDs independently of national omissions."""
    a, b = keyed(before), keyed(after)
    require(all(s.council for s in (*before, *after)), "council missing in regional comparison")

    def area(rows):
        return [s for s in rows if s.state == "QLD" and s.council in history.FNQ_LGAS]

    left, right = area(before), area(after)
    inbound = sum(s.key in a and a[s.key].council not in history.FNQ_LGAS for s in right)
    outbound = sum(s.key in b and b[s.key].council not in history.FNQ_LGAS for s in left)
    result = compare(left, right)
    result["award_only_ids"] -= outbound
    result["inventory_only_ids"] -= inbound
    return dict(result, inbound=inbound, outbound=outbound)


def match(query, sites):
    choices = [row for row in sites if row.state == "QLD" and (row.group, row.name, row.carrier) == query]
    require(len(choices) == 1, "no unique project")
    valid(choices[0])
    return choices[0].key


def check_alternatives(entries, missing, additions):
    require(
        len(entries) == len(set(entries)) and len(missing) == sum(q[1] in missing for q in entries),
        "inconsistent historical alternative list",
    )
    # All five cross-listed entries are specifically Round 5 Telstra.
    require(
        {("Round 5", name, "Telstra") for name in missing} <= set(entries), "alternative context changed"
    )
    present = {match(q, additions) for q in entries if q[1] not in missing}
    require(present == set(keyed(additions)), "changed or unmatched alternative")
    return len(missing)


def senate_entries(body, expected):
    records = re.findall(r"^\d+ (.+?) (PLR \(3\)|[1-5]) (Telstra|Optus) QLD(?: |$)", body, re.MULTILINE)
    require(len(set(records)) == len(records) == expected, "ambiguous parliamentary list")
    return [
        ("Round 3" if number == "PLR (3)" else f"Round {number}", name, carrier)
        for name, number, carrier in records
    ]


# Document 37, Attachment D uses these longer or shorter forms. Restrict
# substitutions to the five identified entries and verify carrier and round.
ALIASES = {
    "Archer River Roadhouse": "Archer River Rh",
    "Bonogin, Sunray Drive": "Bonogin, Sunray Drv (PIP)",
    "Eliot Falls": "Eliot Falls (PIP)",
    "Musgrave River Roadhouse": "Musgrave River Rh",
    "Sunshine Coast Enviro Centre": "Sunshine Coast Enviro Centre (Sunday Creek Camps)",
}


def lifecycle(before, after, document, faq):
    a, b = keyed(before), keyed(after)
    additions = [s for s in after if s.key not in a]
    require(
        "Sites with Replacements" in document[314]
        and "cannot be built" in document[314]
        and "Summary of 66 Replacement Sites" in document[319],
        "programme change headings differ",
    )
    # Independently ordered lists. Row numbers cannot identify pairs.
    originals = senate_entries("\n".join(document[i] for i in range(314, 319)), 15)
    alternatives = senate_entries("\n".join(document[i] for i in range(319, 322)), 16)
    ids = {match((group, ALIASES.get(name, name), operator), before) for group, name, operator in originals}
    require(len(ids) == len(originals) and ids.isdisjoint(b), "original retained or ambiguous")
    require(all(faq.count(f'id="collapse-{k}">') == 1 for k in (9, 10, 11)), "ambiguous FAQ headings")
    approved, rest = faq.split('id="collapse-9">')[1].split('id="collapse-10">')
    enhanced, without = rest.split('id="collapse-11">')[0].split("no alternate coverage solutions")
    require(
        "approved as alternative sites" in approved and "coverage is being enhanced" in enhanced,
        "unreviewed FAQ categories",
    )
    names = re.findall(r"<td>([^<]+), QLD</td>", approved)
    absent = re.findall(r"<p>([^<]+), QLD</p>", without)
    require(len(names) == len(set(names)) and len(absent) == len(set(absent)), "duplicate FAQ entry")
    both = set(names) & set(absent)
    count = check_alternatives(alternatives, both, additions)
    require(
        count == 5 and all(f"<li>{n}, QLD" not in enhanced for n in both), "alternative categories disagree"
    )
    return {
        **compare(before, after),
        "senate_originals_absent": len(ids),
        "senate_alternatives": len(alternatives),
        "alternatives_also_listed_without_programme_solution": count,
    }


def observations(raw, before, after, state):
    # Preserve printed column offsets for the survey carrier marks.
    layout = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", "-f", "13", "-l", "14", "-", "-"],
        input=raw["fnqroc.pdf"],
        capture_output=True,
        timeout=30,
        check=True,
    )
    require(not layout.stderr, "unreviewed survey decoder warnings")
    claims = prior.parse_table(layout.stdout.decode())
    prior._check_observations([asdict(c) for c in claims], prior.REVIEWED_FNQ)
    summary, rows = prior.reconcile(claims, state)
    exact = [r for r in rows if r["regional_site"]]
    proposed = keyed(before)
    for r in exact:
        query = (r["round_name"], r["location"], r["carrier"])
        require(
            match(query, before) == match(query, after) == r["regional_site"]
            and proposed[r["regional_site"]].council in history.FNQ_LGAS,
            "assignment changed",
        )
    school = match(("Round 5", "Rossville State School", "Telstra"), before)
    town = match(("Round 4", "Rossville", "Telstra"), before)
    require(
        school not in keyed(after) and town in keyed(after) and school != town, "school and town conflated"
    )
    require(len(exact) == 17 and summary["regional_upper_bounds"] == 12, "observation review changed")
    return {
        "same_programme_ids": len(exact),
        "unchanged_upper_bounds": summary["regional_upper_bounds"],
        "different_school_project": True,
        "additional_funded_service_intervals": 0,
        "eligible_controls": 0,
        "reassigned_to_alternative": 0,
    }


def anchor(rows, point):
    candidates = [r for r in rows if r.position == point]
    require(
        len(candidates) == 1
        and candidates[0].deployed is True
        and candidates[0].funding_round == "2"
        and re.fullmatch("[0-9]{7}", candidates[0].number),
        "no unique carrier anchor",
    )
    return candidates[0].number


CAPE_YEARS = range(2021, 2027)


def pair_summary(pairs, optus, priority):
    """Each carrier pair represents one distinct, reviewed inventory year."""
    pairs = tuple(pairs)
    numbers = set()
    years = set()
    for year, a, b in pairs:
        require(
            type(year) is int and year in CAPE_YEARS and year not in years,
            "invalid or repeated carrier year",
        )
        years.add(year)
        require(
            a
            and b
            and a.number == b.number
            and re.fullmatch("[0-9]{7}", a.number)
            and a.deployed is True
            and b.deployed is True
            and (a.funding_round, b.funding_round) == ("2", "PL"),
            "incomplete paired carrier evidence",
        )
        numbers.add(a.number)
    require(len(numbers) == 1, "identifier changed")
    return {
        "years_with_both_carriers": len(years),
        "different_positions": sum(a.position != b.position for _, a, b in pairs),
        "both_at_optus_programme_position": sum(a.position == b.position == optus for _, a, b in pairs),
        "telstra_at_priority_programme_position": sum(b.position == priority for _, a, b in pairs),
        "first_public_service": None,
        "independence_established": False,
    }


def cape_check(directory, before, after, state):
    """Look for the co-funded carrier pattern, preserving disagreeing locations."""
    positions = []
    for query in (
        ("Round 2", "Cape Tribulation", "Optus"),
        ("Round 3", "Daintree/Cape Tribulation", "Telstra"),
    ):
        key = match(query, before)
        require(key == match(query, after), "Cape programme award changed")
        row = next(r for r in state if r["MBSP_ID"] == key)
        require(row["LGA"] == "Douglas", "unreviewed Cape assignment")
        positions.append(carrier.point(str(row["Latitude"]), str(row["Longitude"])))
    entries = history.document(history.checked_read(carrier.BASE / "sources.json", carrier.LOCK))["sources"]

    def read(name):
        item = entries[name]
        return read_edition(directory / name, item["bytes"], item["sha256"])

    require(
        history.document(read("rkr.json"))["result"]["license_id"] == "cc-by-2.5"
        and "Creative Commons Attribution 4.0 International"
        in history.document(read("terms.json"))["licenseInfo"],
        "unverified inventory terms",
    )

    def edition(company, year):
        name = f"{company}-{year}.csv"
        result = carrier.Edition(read(name), company, year)
        require(len(result.rows) == entries[name]["data_rows"], "carrier count differs")
        return result

    # The qualified 2022 Optus CSV is the first five-place location match.
    reference = edition("Optus", 2022)
    number = anchor(reference.rows, positions[0])
    require(number == "4873011", "reviewed site identifier changed")
    require(
        all(number not in edition(c, 2020).ids for c in carrier.CARRIERS), "earlier identifier needs review"
    )
    pairs = []
    for year in CAPE_YEARS:
        optus = reference if year == 2022 else edition("Optus", year)
        telstra = edition("Telstra", year)
        require(optus.year == telstra.year == year, "mismatched carrier years")
        pairs.append((year, optus.ids.get(number), telstra.ids.get(number)))
    output = pair_summary(pairs, *positions)
    require(output["years_with_both_carriers"] == len(CAPE_YEARS), "incomplete inventory years")
    return dict(
        output,
        inventory_years=[CAPE_YEARS[0], CAPE_YEARS[-1]],
        absence_in_2020="unknown",
        can_allocate_site_cost=False,
    )


def replay(base, timing, carriers):
    items, raw = sources(base, timing)
    tables = lists(items, raw)
    national, region = [
        history._features(history.document(raw[f"{name}/features_before.json"]), size, name)
        for name, size in (("national", 1338), ("fnq", 258))
    ]
    state = prior.check_subset(region, national)
    a = [s for group in PREFIX for s in tables[group]]
    b = [
        Site(r["Round"], r["MBSP_ID"], r["Location"], r["Grantee"], r["State"], r["LGA"])
        for row in national
        if (r := row["attributes"])["Round"] in PREFIX
    ]
    qld = [[s for s in sites if s.state == "QLD"] for sites in (a, b)]
    return {
        "format": "mbsp-award-history-v1",
        "rounds_1_to_5": compare(a, b),
        "by_round": {group: compare(tables[group], [s for s in b if s.group == group]) for group in PREFIX},
        "round_5a": {
            "unkeyed_proposals": len(tables["Round 5A"]),
            "inventory": sum(r["attributes"]["Round"] == "Round 5A" for r in national),
            "shared_ids": None,
        },
        "regional_rounds_1_to_4": regional(*[[s for s in rows if s.group != "Round 5"] for rows in qld]),
        "queensland": lifecycle(*qld, pages(raw["senate.pdf"], 314, 321), raw["faq.html"].decode()),
        "observations": observations(raw, *qld, state),
        "cape_tribulation": cape_check(carriers, *qld, state),
        "control_history": "not_estimable",
        "reasons": [
            "historical membership differs",
            "uncertain service onset, alternatives and interruptions",
            "no complete untreated or not-yet-treated inventory",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--timing", type=Path, required=True)
    parser.add_argument("--carriers", type=Path, required=True)
    options = parser.parse_args()
    try:
        result = replay(options.sources, options.timing, options.carriers)
    except (ValueError, OSError, BadZipFile, ET.ParseError, KeyError, subprocess.SubprocessError):
        parser.error("unverified award or history edition")
    sys.stdout.buffer.write(history.json_bytes(result))
