# SPDX-License-Identifier: Apache-2.0
"""Challenge programme timing with frozen public deployment inventories, offline only."""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter, defaultdict
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path
from typing import NamedTuple

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_mbsp_inventory as files

BASE = Path(__file__).resolve().parents[1] / "conductor/verification/track-08-20261219/carrier-editions"
LOCK = "b09bad83ee39ab2d3713f0d4daee3d2482cb0b4add284cf374558b6f7286cbf0"
MBSP = "Federal Mobile Black Spot Program (MBSP)"
CARRIERS = ("Optus", "Telstra")
YEARS = range(2018, 2027)
CASES = {"MBSP2-QLD-019", "MBSP2-QLD-063"}


def require(condition, error):
    if not condition:
        raise ValueError(error)


def read(fd, name, sha):
    require(Path(name).name == name, "expected a leaf name")
    raw, _ = files._read_regular(fd, name)
    require(hashlib.sha256(raw).hexdigest() == sha, f"changed public edition {name}")
    return raw


def point(lat, lon):
    try:
        x, y = Decimal(lat), Decimal(lon)
        require(x.is_finite() and y.is_finite() and abs(x) <= 90 and abs(y) <= 180, "invalid position")
        return (x, y)
    except InvalidOperation as error:
        raise ValueError("malformed position") from error


def rounded(pair, places):
    return tuple(round_to(x, places) for x in pair)


def round_to(value, places):
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)


class Project(NamedTuple):
    key: str
    carrier: str
    position: tuple
    funding_round: str
    month: int | None


class Site(NamedTuple):
    position: tuple
    number: str
    funding_round: str
    deployed: bool


def register(index, key, item):
    """Keep repeated keys ambiguous, even when the rows look identical."""
    index[key] = item if key not in index else None


class Edition:
    """One MNO inventory, with year errors ineligible even for coordinate screens."""

    def __init__(self, raw, carrier, year):
        self.carrier, self.year = carrier, year
        self.rows, self.ids = [], {}
        self.year_errors = 0
        reader = csv.DictReader(io.StringIO(raw.decode("latin-1"), newline=""), strict=True)
        header = reader.fieldnames or []
        fields = {"Year", "MNO", "Latitude", "Longitude"}
        funding = {"RFNSA ID", "Co_funded", "Co_contribution_program", "Round"}
        bands = [k for k in header if re.fullmatch(r"(?:GSM|UMTS|WCDMA|LTE|NR)[0-9]+", k)]
        require(
            len(header) == len(set(header)) and fields.issubset(header) and bands, "invalid site schema"
        )
        require(funding.intersection(header) == (funding if year >= 2020 else set()), "wrong vintage")
        for record in reader:
            require(
                None not in record and None not in record.values() and record["MNO"] == carrier, "wrong row"
            )
            require(all(record[k] in ("", "Y") for k in bands), "unexpected band flag")
            valid = record["Year"] == str(year)
            self.year_errors += not valid
            number = record.get("RFNSA ID", "").strip()
            federal = record.get("Co_funded") == "Y" and record["Co_contribution_program"].strip() in (
                MBSP,
                MBSP + " + QLD",
            )
            site = Site(
                point(record["Latitude"], record["Longitude"]),
                number if re.fullmatch(r"[0-9]{7}", number) else "",
                record["Round"].strip() if federal else "",
                valid and any(record[k] == "Y" for k in bands),
            )
            self.rows.append(site)
            if site.number:
                register(self.ids, site.number, site)
        require(self.rows, "empty site release")

    def matches(self, group, places):
        """Retain contested pairs for conflict checks. Only singleton pairs can link."""
        projects, candidates = defaultdict(list), defaultdict(list)
        for p in group:
            if p.carrier == self.carrier:
                projects[rounded(p.position, places)].append(p)
        for site in self.rows:
            key = rounded(site.position, places)
            if key in projects:
                candidates[key].append(site)
        for key, rows in candidates.items():
            unique = len(rows) == len(projects[key]) == 1
            for p in projects[key]:
                for site in rows:
                    if site.deployed:
                        yield p, site, unique


def compatible(editions, p, number):
    """Other operators' rounds are unrelated, even with a shared RFNSA number."""
    for e in editions:
        if e.carrier != p.carrier or number not in e.ids:
            continue
        row = e.ids[number]
        if row is None or (row.deployed and row.funding_round and row.funding_round != p.funding_round):
            return False
    return True


def earlier(year, p):
    return p.month is not None and 100 * year + 1 < p.month


def screen(group, selected, editions, places):
    """Check all Queensland projects for competing identities before selecting the cohort."""
    owners, numbers, hits = defaultdict(set), defaultdict(set), defaultdict(set)
    candidates, prior = set(), set()
    for e in editions:
        for p, site, unique in e.matches(group, places):
            if e.year < 2020 and unique:
                candidates.add(p.key)
                if earlier(e.year, p):
                    prior.add(p.key)
            elif site.number:
                owners[p.carrier, site.number].add(p.key)
                numbers[p.key].add(site.number)
                if unique and e.ids.get(site.number) and site.funding_round == p.funding_round:
                    hits[p.key].add(e.year)

    first, discordant = Counter(), Counter()
    shared, early, coarser, prior_disagreements = set(), 0, 0, 0
    for p in group:
        if p.key not in selected or not hits[p.key] or len(numbers[p.key]) != 1:
            continue
        (number,) = numbers[p.key]
        if owners[p.carrier, number] != {p.key} or not compatible(editions, p, number):
            continue
        year = min(hits[p.key])
        first[str(year)] += 1
        early += earlier(year, p)
        for e in editions:
            site = e.ids.get(number)
            if not site or not site.deployed:
                continue
            if e.carrier != p.carrier:
                if e.year in hits[p.key]:
                    shared.add(p.key)
                continue
            if site.funding_round != p.funding_round or rounded(site.position, places) == rounded(
                p.position, places
            ):
                continue
            discordant[str(e.year)] += 1
            prior_disagreements += e.year < year
            if (p.carrier, e.year) == ("Telstra", 2021):
                lat, lon = p.position
                coarser += site.position == (round_to(lat, 4), round_to(lon, 3))

    return {
        "sites": len(selected),
        "anchored": first.total(),
        "without_anchor": len(selected) - first.total(),
        "earlier": early,
        "first_inventory_year": dict(first),
        "candidate_before_july_2019": len(candidates & selected),
        "candidate_also_before_completion_month": len(prior & selected),
        "discordant_site_editions": discordant.total(),
        "discordant_by_year": dict(discordant),
        "discordant_before_first_match": prior_disagreements,
        "consistent_with_telstra_precision": coarser,
        "sites_with_same_id_in_other_carrier_that_year": len(shared),
    }


def projects(data, selected):
    require(
        data["geometryType"] == "esriGeometryPoint"
        and data["spatialReference"] == {"wkid": 4326, "latestWkid": 4326}
        and not data.get("exceededTransferLimit"),
        "unexpected programme geography",
    )
    group = []
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for feature in data["features"]:
        r = feature["attributes"]
        require(r["State"] == "QLD", "unexpected state")
        month = None
        if r["Completion_Date"] != "<Null>":
            name, year = r["Completion_Date"].split(", ")
            month = 100 * int(year) + months.index(name) + 1
        funding_round = r["Round"].removeprefix("Round ")
        if funding_round == "3":
            require(r["MBSP_ID"].startswith("MBSPPL-"), "unresolved priority round")
            funding_round = "PL"
        group.append(
            Project(r["MBSP_ID"], r["Grantee"], point(r["Latitude"], r["Longitude"]), funding_round, month)
        )
    require(len(group) == len({p.key for p in group}) == 258, "incomplete Queensland frame")
    require(
        len(selected) == 17
        and CASES <= selected <= {p.key for p in group if p.carrier in CARRIERS and p.month},
        "unresolved regional cohort",
    )
    return group


def release(entries, data):
    catalogue = files._parse_document(data["rkr.json"])
    terms = files._parse_document(data["terms.json"])
    require(
        catalogue["success"] is True
        and catalogue["result"]["license_id"] == "cc-by-2.5"
        and "Creative Commons Attribution 4.0 International" in terms["licenseInfo"],
        "unverified terms",
    )
    resources = catalogue["result"]["resources"]
    for name, entry in entries.items():
        if name.endswith((".csv", ".pdf")):
            match = [r for r in resources if r["name"] == entry["resource"]]
            require(
                len(match) == 1 and match[0]["url"] == entry["url"] and match[0]["size"] == entry["bytes"],
                "ambiguous release",
            )
            digest = match[0]["hash"]
            if digest:
                require(
                    hashlib.md5(data[name], usedforsecurity=False).hexdigest() == digest,
                    "catalogue hash mismatch",
                )
    editions = []
    for carrier in CARRIERS:
        for year in YEARS:
            name = f"{carrier}-{year}.csv"
            e = Edition(data[name], carrier, year)
            require(len(e.rows) == entries[name]["data_rows"], "row count mismatch")
            editions.append(e)
    return editions


def replay(root):
    with files._directory(BASE) as fd:
        entries = files._parse_document(read(fd, "sources.json", LOCK))["sources"]
    with files._directory(root) as fd:
        data = {name: read(fd, name, entry["sha256"]) for name, entry in entries.items()}
    require(all(len(data[k]) == entry["bytes"] for k, entry in entries.items()), "changed size")
    projection = json.loads(data["selected.json"])
    require(projection == sorted(set(projection)), "ambiguous cohort")
    selected = set(projection)
    group = projects(json.loads(data["selection.json"], parse_float=Decimal), selected)
    editions = release(entries, data)
    return {
        "scope": "carrier_deployment_inventory_only",
        "matching_basis": "published_numeric_attributes_only",
        "geodetic_equivalence_established": False,
        "annual_inventory_month_day": "01-31",
        "cofunding_as_at_2020": "2020-06-30",
        "manifest_sha256": LOCK,
        "inventory_count": len(editions),
        "inventory_rows": sum(len(e.rows) for e in editions),
        "wrong_year_excluded": {f"{e.carrier}-{e.year}": e.year_errors for e in editions if e.year_errors},
        "five_places": screen(group, selected, editions, 5),
        "two_optus_cases_five_places": screen(group, CASES, editions, 5),
        "four_places_sensitivity_only": screen(group, selected, editions, 4),
        "first_retail_service": None,
        "absence": "unknown",
        "treatment_admitted": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay(args.sources), sort_keys=True, indent=2))
    except (ValueError, OSError, KeyError, TypeError, csv.Error, InvalidOperation) as error:
        parser.error(str(error))
