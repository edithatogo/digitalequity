# SPDX-License-Identifier: Apache-2.0
"""Opt in to a second clock, vector and graph implementation for the TMR release."""

import argparse
import sys
import unittest
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import priority_links as audit


class Replay(unittest.TestCase):
    def test_published_months_against_sorted_columns_and_union_sets(self):
        result = audit.audit(ROOT)
        _, sources = audit.inventory(ROOT, "priority", audit.LOCK, audit.HERE)
        counts, positives = Counter(), {}
        # Compare complete text rows before numeric conversion. The locked files have
        # identical column order and no embedded delimiters in the timing fields.
        vectors = {}
        links = []
        for label in result["months"]:
            raw = audit.snapshot(ROOT, sources[label])
            header, *body = raw.decode("ascii").splitlines()
            columns = [tuple(map(int, c.strip("\"'").split("->"))) for c in header.split(",")[1:]]
            if links:
                self.assertEqual(columns, links)
            links = columns
            selected = set()
            for row in body:
                stamp, _, text = row.partition(",")
                if not stamp:
                    continue
                fmt = "%d/%b/%y %I:%M:00.000000000 %p" if stamp.endswith("M") else "%d/%m/%Y %H:%M"
                t = datetime.strptime(stamp, fmt)
                counts[t] += 1
                vectors.setdefault(t, set()).add(text)
                if label in {"2023-05", "2023-07"} and (t - timedelta(seconds=1)).strftime("%Y-%m") == label:
                    selected.update(k for k, v in zip(links, text.split(","), strict=True) if float(v) > 0)
            positives[label] = selected
        self.assertEqual(len(vectors), result["unique_ends_all_files"])
        self.assertEqual(sum(v > 1 for v in counts.values()), result["overlap"]["repeated_ends"])
        differing = [t for t, strings in vectors.items() if len(strings) > 1]
        self.assertEqual(differing, [datetime(2023, 3, 1)])
        self.assertEqual(len(differing), result["overlap"]["conflicting_ends"])
        first, last = positives["2023-05"], positives["2023-07"]
        self.assertEqual((len(first), len(last)), (143, 140))
        groups = [{node} for node in {point for link in links for point in link}]
        for a, b in links:
            touching = [group for group in groups if a in group or b in group]
            for group in touching:
                groups.remove(group)
            groups.append(set.union(*touching))
        self.assertEqual(len(groups), result["split"]["component_count"])
        sites = set.union(*sorted(groups, key=min)[::2])
        for tag, left in (("alternating", set(sorted(links)[::2])),
                          ("components", {e for e in links if set(e) <= sites})):
            a, b = first & left, last - left
            answer = result["split"][tag]["positive"]
            self.assertEqual(answer["edges"], [len(a), len(b)])
            self.assertEqual(answer["shared_nodes"], len(set.union(*map(set, a)) & set.union(*map(set, b))))
            self.assertEqual(answer["reversed_pairs"], len({k[::-1] for k in a} & b))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    ROOT = parser.parse_args().source_root
    unittest.main(argv=[sys.argv[0]])
