# SPDX-License-Identifier: Apache-2.0
"""Compare an external survey profile with numeric OOXML fields and flagged cells."""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

# Frozen full outputs from the 19 December 2026 qualification, including refusal decisions.
REPORT = (30311, "c2109b8f5d0a98368da35f511bc74adf5956b92969d0500a88628478c71f463c")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify(source, path):
    report = json.loads(read_edition(path, *REPORT))
    data = source.read_bytes()
    check(hashlib.sha256(data).hexdigest() == "dbaa60be82a6961b47691a5eb079369bb89103e051bb21bfe84feca59306f5d4",
          "survey release changed")
    with ZipFile(BytesIO(data)) as book:
        strings = ["".join(s.itertext()) for s in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        count, percent = [{c.get("r"): strings[int(v)] if c.get("t") == "s" else float(v)
                           for c in ET.fromstring(book.read(f"xl/worksheets/sheet{i}.xml")).iterfind(".//{*}c")
                           if (v := c.findtext("{*}v"))} for i in (6, 7)]
    check(report["joint_estimate"] is None and report["claims"] is None
          and report["release_authorised"] is False and report["decisions"]["modality"]["status"] == "blocked",
          "unsupported joint or service result")
    total = Counter()
    flagged = set()
    for col, margin in zip("FGHIJKLMN", report["margins"], strict=True):
        dimension = "irsd_2016" if col in "FGHIJ" else "australia" if col == "N" else "remoteness_2016"
        check(margin["dimension"] == dimension and count[col+"6"] == percent[col+"6"]
              and margin["stratum"] == " ".join(count[col+"6"].split()), "survey margin differs")
        check(col == margin["column"] and margin["total_persons_thousands"] == count[col+"16"]
              and margin["total_rse_percent"] == count[col+"45"], "denominator or uncertainty")
        check(margin["rounded_zero_population_error"] is (count[col+"45"] == 0),
              "population rounding flag differs")
        total["population_cells"] += 2
        for n, obs in enumerate(margin["observations"], 9):
            value, error = col + str(n), col + str(n+29)
            check(obs["group"] == count["A"+str(n+29)] == percent["A"+str(n+29)]
                  == count["A"+str(n)].removesuffix("(c)") == percent["A"+str(n)].removesuffix("(c)"),
                  "survey group differs")
            check((obs["estimate_row"], obs["uncertainty_row"]) == (n, n+29), "wrong source location")
            check([obs[k] for k in ("persons_thousands", "estimate_rse_percent", "proportion_percent",
                                     "margin_95_percentage_points")] ==
                  [count[value], count[error], percent[value], percent[error]], "source cell differs")
            check(obs["rounded_zero_error"] is (count[error] == 0 or percent[error] == 0),
                  "estimate rounding flag differs")
            check(obs["estimate_quality"] in {"published", "use_with_caution"}, "unknown quality")
            if obs["estimate_quality"] == "use_with_caution":
                flagged.add(value)
            total["measure_cells"] += 4
        check(len(margin["observations"]) == 6, "missing or unexpected group")
    check(flagged == {"M11", "G13", "H13", "J13", "L13", "M13"}, "published caution flags differ")
    return dict(total, flagged=len(flagged))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.source, args.report), indent=2))
