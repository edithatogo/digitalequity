# SPDX-License-Identifier: Apache-2.0
"""Check public Cairns household diary editions offline, without exporting records."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition


@dataclass(frozen=True)
class Edition:
    period: str
    vintage: int
    size: int
    sha256: str
    schema_sha256: str
    tables: tuple[tuple[str, int], ...]


# Queensland Department of Transport and Main Roads. See the versioned source
# receipt for licence and attribution. Counts describe table sizes, never weights.
EDITIONS = (
    Edition("2014", 2016, 17_301_504,
            "30c04ae1062395fe86030ffd12e95d4b447f92c13ac184728449875f735ea796",
            "77d0fd91a4f84a683cc726ce59fedc1706e3b4ea6ab2086f34d6b7f2d3ec22e6",
            (("1_CNS_HOUSEHOLDS_14", 2371), ("2_CNS_PERSONS_14", 5888),
             ("4_CNS_STOPS_14", 18992), ("5_CNS_TRIPS_14", 18259))),
    Edition("2022-23", 2021, 13_815_808,
            "41750fb5322b451857848a40b66bc8c36e4ba0dc9425e3a9ce482cc12288c3ca",
            "6d10a1a5c4dfe36f8b1a29cd004e24ceaaa456a44193295d478fcee85bf079d0",
            (("1_QTS_HOUSEHOLDS", 2220), ("2_QTS_PERSONS", 4513),
             ("4_QTS_STOPS", 10975), ("5_QTS_TRIPS", 10665))),
)


def required_fields(edition):
    """Identify native tables and types without joining people or inferring paths."""
    household, person, stops, trips = (name for name, _ in edition.tables)
    older = edition.vintage == 2016
    codes = ({"ORIG_SA1_2016": "Long Integer", "DEST_SA1_2016": "Long Integer"} if older
             else {"ORIGSA1_2021": "Double", "DESTSA1_2021": "Double"})
    journey = dict(codes, STARTIME="Integer", ARRTIME="Integer", TRAVTIME="Integer",
                   PERSID="Text (255)", TRIPID="Text (255)" if older else "Double")
    mode = ({"LINKMODE": "Byte", "TIMEMODE": "Byte", "TRIPWGT14": "Double"} if older
            else {"MAINMODE": "Text (255)", "TRIPWGT22": "Single"})
    return {
        household: {"HHID": "Text (13)" if older else "Double", "TRAVDATE": "Byte",
                    "TRAVMONTH": "Byte", "TRAVYEAR": "Integer", "TRAVDOW": "Byte"},
        person: {"PERSID": "Text (255)", "HHID": "Text (255)" if older else "Double",
                 **({"PERSWGT14": "Double"} if older else {"PERSWGT22": "Single"})},
        stops: dict(journey, STOPID="Text (255)" if older else "Double"),
        trips: {**journey, **mode},
    }


def check_schema(edition, ddl):
    """Fail on duplicated tables or fields and missing or retyped required fields."""
    required = required_fields(edition)
    seen = set()
    for name, block in re.findall(r"^CREATE TABLE \[([^\]\n]+)\]\s*\(\n(.*?)^\);", ddl, re.M | re.S):
        if name not in required:
            continue
        if name in seen:
            raise ValueError(f"duplicate survey table {name}")
        seen.add(name)
        fields = {}
        for line in block.splitlines():
            match = re.fullmatch(r"\s*\[([^\]]+)\]\s+(.+)", line)
            if not match or match[1] in fields:
                raise ValueError(f"invalid or repeated field in {name}")
            fields[match[1]] = match[2].strip().removesuffix(",").removesuffix(" NOT NULL")
        if not required[name].items() <= fields.items():
            raise ValueError(f"wrong diary fields or types for {name}")
    if seen != required.keys():
        raise ValueError("missing travel survey table")
    return seen


def native(executable, *args):
    result = subprocess.run([executable, *args], capture_output=True, timeout=30, check=True)
    if result.stderr:
        raise ValueError(f"unexpected {executable} diagnostic")
    return result.stdout


def summary(edition):
    return {
        "period": edition.period, "sa1_vintage": edition.vintage, "sha256": edition.sha256,
        "schema_sha256": edition.schema_sha256, "scope": "schema_metadata_only",
        "unweighted_table_sizes": dict(edition.tables), "weights_applied": False,
        "role": "household_travel_diary", "fit_authorised": False,
        "missing_evidence": ["route_and_operating_conditions", "verified_instrument_and_timestamps",
                             "prospective_spatial_and_temporal_holdouts"],
        "assessment_status": "scenario_only", "validated_travel_seconds": None,
        "baseline_comparison": None, "heldout_accuracy": None,
    }


def inspect(edition, path):
    raw = read_edition(path, edition.size, edition.sha256)
    # Both utilities must inspect the same checked bytes, even if the input changes.
    with tempfile.TemporaryDirectory() as folder:
        snapshot = Path(folder) / "survey.accdb"
        snapshot.write_bytes(raw)
        ddl = native("mdb-schema", snapshot)
        if hashlib.sha256(ddl).hexdigest() != edition.schema_sha256:
            raise ValueError("unrecognised schema output")
        check_schema(edition, ddl.decode("utf-8"))
        for table, expected in edition.tables:
            if native("mdb-count", snapshot, table) != f"{expected}\n".encode("ascii"):
                raise ValueError(f"unexpected table count for {table}")
    return summary(edition)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--survey-2014", type=Path, required=True)
    parser.add_argument("--survey-2022-23", type=Path, required=True)
    args = parser.parse_args()
    try:
        for tool in ("mdb-schema", "mdb-count"):
            if native(tool, "--version") != b"mdbtools v1.0.1\n":
                raise ValueError("expected mdbtools v1.0.1")
    except (ValueError, OSError, subprocess.SubprocessError):
        parser.error("both editions require mdb-schema and mdb-count from mdbtools v1.0.1")
    results = []
    for edition, path in zip(EDITIONS, (args.survey_2014, args.survey_2022_23), strict=True):
        try:
            results.append(inspect(edition, path))
        except ValueError:
            parser.error(f"{edition.period} source, schema or table counts failed verification")
        except (OSError, subprocess.SubprocessError):
            parser.error(f"{edition.period} file or MDB reader unavailable")
    print(json.dumps({"mdbtools": "1.0.1", "editions": results}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
