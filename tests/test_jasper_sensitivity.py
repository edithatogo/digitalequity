# SPDX-License-Identifier: Apache-2.0
"""Fictional transition tests. Supply the two external source roots for independent native checks."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jasper_sensitivity as analysis


def block(i, count=2, kind="Residential", island=False):
    return SimpleNamespace(
        code=str(i),
        kind=kind,
        persons=count,
        sa2=analysis.mesh.ISLANDS if island else "other",
        sa3="31501" if island else "30601",
    )


def seen(opportunity, change):
    return analysis.Evidence(frozenset(opportunity), frozenset(change))


class Checks(unittest.TestCase):
    def test_complete_windows_and_shared_cells(self):
        both = analysis.spatial([0, 1, 2, 4, 5, 6, 10], [1, 1, 1, 1, 1, 1, 2], 4, 2)
        self.assertEqual(both, ({1, 2}, {1}))
        for pos, ids in (
            ([0, 1, 2, 4, 6, 8, 9, 10], [1] * 8),
            ([0, 1, 4, 5], [1, 1, 1, 2]),
            ([3, 4, 7, 8], [1] * 4),
        ):
            self.assertFalse(analysis.spatial(pos, ids, 4, 2)[1])

    def test_malformed_overlapping_and_outside_assignments(self):
        for pos, ids in (
            ([0, 0], [1, 2]),
            ([4, 3], [1, 1]),
            ([1, 2], [1]),
            ([-1], [1]),
            ([16], [1]),
            ([1], [-3]),
            ([1], [-4]),
            ([True], [1]),
            ([0], [True]),
            ([1], [0]),
            ([1], [3]),
            ([1.0], [1]),
        ):
            with self.subTest(pos=pos, ids=ids), self.assertRaises(ValueError):
                analysis.spatial(pos, ids, 4, 2)
        self.assertEqual(analysis.spatial([], [], 4, 2), (set(), set()))

    def test_every_loss_mechanism_and_unknown(self):
        # Block 9 retains no opportunity. 8 retains an opportunity without change.
        evidence = {
            "primary": {
                "allow_advisory": seen(range(1, 9), range(1, 8)),
                "primary": seen(range(1, 8), range(1, 7)),
                "strong": seen(range(1, 7), [1, 2, 3]),
            },
            "extra_cell": {
                "allow_advisory": seen(range(1, 8), range(1, 7)),
                "primary": seen(range(1, 6), [1, 2, 4]),
                "strong": seen([1, 2, 3, 4], [1]),
            },
        }
        groups = analysis.mechanisms(evidence, 9)
        self.assertEqual(groups["retained"], {1})
        self.assertEqual(groups["joint_only_loss"], {2})
        self.assertEqual(groups["edge_loss"], {3})
        self.assertEqual(groups["likelihood_loss"], {4})
        self.assertEqual(groups["either_loss"], {5, 6})
        self.assertEqual(groups["advisory_only"], {7})
        self.assertEqual(groups["observed_without_change"], {8})
        self.assertEqual(groups["no_opportunity"], {9})

    def test_invalid_nesting_and_ineligible_changes(self):
        ev = {guard: {mode: seen([1], [1]) for mode in analysis.radar.MODES} for guard in analysis.GUARDS}
        for bad in (seen([], [1]), seen([1, 2], [1]), seen([1], [2]), seen([3], [])):
            with patch.dict(ev["extra_cell"], {"strong": bad}), self.assertRaises(ValueError):
                analysis.mechanisms(ev, 2)
        with patch.dict(ev["primary"], {"primary": seen([1], [])}), self.assertRaises(ValueError):
            analysis.mechanisms(ev, 2)

    def test_whole_block_counts_and_disjoint_partition(self):
        blocks = [block(1, 0, "Water"), block(2, 7, "Water"), block(3, 8, island=True)]
        groups = {"a": {1, 2}, "b": {3}}
        result = analysis.strata(blocks, ["internal", "possible_clip", "outside"], groups)
        self.assertEqual(result["all"]["a"], {"blocks": 2, "persons_in_blocks": 7})
        self.assertEqual(result["water_and_zero"]["a"]["blocks"], 1)
        self.assertEqual(result["torres_strait_islands"]["b"]["persons_in_blocks"], 8)
        self.assertEqual(result["island_status_unknown"]["a"]["blocks"], 2)
        for bad in ({"a": {1, 2}}, {"a": {1, 2}, "b": {2, 3}}, {"a": {1, 2, 4}}):
            with self.assertRaises(ValueError):
                analysis.strata(blocks, ["internal"] * 3, bad)

    def test_unavailable_geography_cannot_contribute(self):
        evidence = {g: {m: seen([1], [1]) for m in analysis.radar.MODES} for g in analysis.GUARDS}
        for bad_place in ("outside", "invalid"):
            with self.assertRaises(ValueError):
                analysis.sensitivity([block(1)], [bad_place], evidence)
        for bad in (True, 1.0):
            with self.assertRaises(ValueError):
                analysis.strata([block(1)], ["internal"], {"a": {bad}})

    def test_scale_loss_retains_opportunity_distinction(self):
        blocks = [block(i, count=i) for i in (1, 2, 3)]
        single = seen([1, 2, 3], [1, 2, 3])
        square = seen([1, 2], [1])
        result = analysis.square_loss(blocks, single, square)
        self.assertEqual(result["paired_square_without_target"]["persons_in_blocks"], 2)
        self.assertEqual(result["no_paired_square"]["persons_in_blocks"], 3)
        with self.assertRaises(ValueError):
            analysis.square_loss(blocks, square, single)

    def test_partial_or_unreviewed_inputs_produce_no_summary(self):
        with tempfile.TemporaryDirectory() as root:
            for flags in ([], ["--offline"]):
                r = subprocess.run(
                    [
                        sys.executable,
                        "-IBS",
                        analysis.__file__,
                        *flags,
                        "--geography-root",
                        root,
                        "--radar-root",
                        root,
                    ],
                    capture_output=True,
                    check=False,
                )
                self.assertEqual((r.returncode, r.stdout), (2, b""))
        with patch.object(analysis, "PLAN", "0" * 64), self.assertRaises(ValueError):
            analysis.pinned()


if __name__ == "__main__" and "--result" in sys.argv:
    import numpy as np
    import rasterio

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import native_jasper_gfm as raw

    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--radar-root", type=Path, required=True)
    parser.add_argument("--geography-root", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.result.read_bytes())

    class Native(unittest.TestCase):
        def test_output_binding(self):
            receipt = json.loads((analysis.FOLDER / "qualification.json").read_bytes())
            self.assertEqual(analysis.sha256(args.result), receipt["result_sha256"])
            for name, expected in receipt["code_sha256"].items():
                self.assertEqual(analysis.sha256(analysis.HERE.parents[2] / name), expected)
            self.assertEqual(report["protocol_sha256"], analysis.PLAN)
            self.assertEqual(report["native_ordinal_sha256"], analysis.ORDER)

        def test_independent_windows(self):
            checked = analysis.pinned()
            blocks, features, refs = analysis.mesh.load(args.geography_root)
            analysis.inventory(args.radar_root, "gfm", refs["gfm_lock_sha256"])
            bbox = analysis.mesh.frozen(analysis.HERE / "gfm-protocol.json", refs["gfm_protocol_sha256"])[
                "selection_bbox_wgs84"
            ]
            row, col = raw.centres()
            with rasterio.Env(PROJ_NETWORK="OFF", GDAL_NUM_THREADS="1", GDAL_CACHEMAX=64 * 1024**2):
                win, keep = raw.g.grid(bbox)
                where = [analysis.mesh.extent(f.bounds, bbox) for f in features]
                labels = analysis.support.assignment(features, where, win, keep)
            r, c = np.nonzero(keep.reshape(win[0][1] - win[0][0], win[1][1] - win[1][0]))
            np.testing.assert_array_equal(row, win[0][0] + r)
            np.testing.assert_array_equal(col, win[1][0] + c)
            r, c = row - row.min(), col - col.min()
            frames = []
            for tag in ("base", "event"):
                catalogue = json.loads((args.radar_root / f"GFM-{tag}.json").read_bytes())
                observed = []
                for item in catalogue["features"]:
                    layers = [
                        raw.read_tiles(args.radar_root / Path(item["assets"][key]["href"]).name, row, col)
                        for key in (
                            "ensemble_flood_extent",
                            "exclusion_mask",
                            "advisory_flags",
                            "ensemble_likelihood",
                        )
                    ]
                    if (layers[0] == 255).all():
                        self.assertTrue(all(np.all(layer == 255) for layer in layers))
                    else:
                        observed.append(layers)
                (data,) = observed
                frames.append(data)

            def compare(mask, owner):
                grid = np.zeros((r.max() + 1, c.max() + 1), dtype=np.int32)
                grid[r[mask], c[mask]] = owner[mask]
                corners = grid[:-1, :-1]
                same = (corners == grid[:-1, 1:]) & (corners == grid[1:, :-1]) & (corners == grid[1:, 1:])
                return {
                    "single": set(np.unique(owner[mask]).tolist()),
                    "joint_square": set(np.unique(corners[same & (corners > 0)]).tolist()),
                }

            for mode in ("strong", "primary", "allow_advisory"):
                good = np.ones(row.size, dtype=bool)
                blank = np.zeros(row.size, dtype=bool)
                for value, excl, advice, likelihood in frames:
                    blank |= (value == 255) & (likelihood == 255)
                    good &= (
                        (value != 255)
                        & (excl == 0)
                        & (advice != 255)
                        & (likelihood != 255)
                        & (value == (likelihood >= 50))
                    )
                    if mode != "allow_advisory":
                        good &= advice == 0
                    if mode == "strong":
                        good &= (likelihood <= 25) | (likelihood >= 75)
                old, new = frames[0][0], frames[1][0]
                for guard, owner in labels.items():
                    self.assertEqual(
                        hashlib.sha256(owner.astype("<i4").tobytes()).hexdigest(),
                        checked["spatial_sha256"][guard],
                    )
                    for subset, title in ((owner > 0, "assigned"), (owner <= 0, "spatially_withheld")):
                        actual = report["centre_accounting"][guard][mode][title]
                        independently = {
                            "unobserved_in_either": int((subset & blank).sum()),
                            "other_unavailable": int((subset & ~blank & ~good).sum()),
                        }
                        for a, b, label in (
                            (0, 0, "no_to_no"),
                            (0, 1, "no_to_detection"),
                            (1, 0, "detection_to_no"),
                            (1, 1, "detection_to_detection"),
                        ):
                            independently[label] = int((subset & good & (old == a) & (new == b)).sum())
                        self.assertEqual(actual, independently)
                    observed = compare((owner > 0) & good, owner)
                    active = compare((owner > 0) & good & (old == 0) & (new == 1), owner)
                    losses = report["single_to_square_loss"][guard][mode]
                    removed = active["single"] - active["joint_square"]
                    for key, affected in (
                        ("paired_square_without_target", removed & observed["joint_square"]),
                        ("no_paired_square", removed - observed["joint_square"]),
                    ):
                        self.assertEqual(
                            losses[key],
                            {
                                "blocks": len(affected),
                                "persons_in_blocks": sum(blocks[i - 1].persons for i in affected),
                            },
                        )
                    for scope, ids in active.items():
                        actual = report["whole_block_sensitivity"][scope]["by_rule"][guard][mode]
                        flags = bytearray(len(blocks))
                        for i in observed[scope]:
                            flags[i - 1] = 1
                        for i in ids:
                            self.assertEqual(flags[i - 1], 1)
                            flags[i - 1] = 2
                        self.assertEqual(
                            actual["ordered_block_states_sha256"], hashlib.sha256(flags).hexdigest()
                        )
                        self.assertEqual(
                            actual["with_change"],
                            {
                                "blocks": len(ids),
                                "persons_in_blocks": sum(blocks[i - 1].persons for i in ids),
                            },
                        )
                        self.assertEqual(
                            actual["blocks_without_opportunity"], len(blocks) - len(observed[scope])
                        )

        def test_denominators_and_stopping(self):
            for summary in report["whole_block_sensitivity"].values():
                subsets = summary["partition"]
                for name, totals in analysis.pinned()["denominators"].items():
                    for metric, value in totals.items():
                        self.assertEqual(sum(t[metric] for t in subsets[name].values()), value)
                for metric in ("blocks", "persons_in_blocks"):
                    for key, summary_ in subsets["all"].items():
                        self.assertEqual(
                            sum(v[key][metric] for name, v in subsets.items() if name.startswith("sa3_")),
                            summary_[metric],
                        )
                        self.assertEqual(
                            sum(
                                subsets[name][key][metric]
                                for name in ("internal", "possible_clip", "outside", "invalid")
                            ),
                            summary_[metric],
                        )
                self.assertEqual(subsets["torres_strait_islands"]["no_opportunity"]["blocks"], 19)
            for key in (
                "population_exposed",
                "causal_effect",
                "inundated_land_area",
                "population_coverage_rate",
                "island_status_outside_named_check",
                "all_water_footprint",
                "individual_location",
                "travel_continuity",
                "dependency_links",
                "service_disruption",
                "person_hours",
                "reliability",
                "scientific_acceptance",
            ):
                self.assertIsNone(report[key])
            self.assertIs(report["scenario_validation_eligible"], False)
            self.assertIs(report["publication_authorised"], False)

        def test_withheld_owners_are_checked_even_when_nodata(self):
            pos = np.array([0, 1], dtype="int64")
            regular = np.array([1, 1], dtype="int32")
            empty = {mode: np.array([20, 20], dtype="uint8") for mode in analysis.radar.MODES}
            for positions, primary, extra in (
                (pos, [-3, 1], [-1, 1]),
                (pos, [-4, 1], [0, 1]),
                (pos, [0, 1], [1, 1]),
                (pos, [2, 1], [-1, 1]),
                (pos, [True, True], regular),
                (pos.astype(float), regular, regular),
                (pos + 2**32, regular, regular),
                (np.array([1, 1]), regular, regular),
            ):
                with self.subTest(primary=primary, extra=extra), self.assertRaises(ValueError):
                    analysis.evaluate(
                        [block(1)],
                        ["internal"],
                        positions,
                        {"primary": np.asarray(primary), "extra_cell": np.asarray(extra)},
                        empty,
                    )

        def test_all_pair_categories(self):
            pairs = np.arange(81, dtype=np.uint8)
            expected = []
            for a in range(9):
                for b in range(9):
                    expected.append(4 if 2 in (a, b) else 5 if max(a, b) > 1 else a * 2 + b)
            np.testing.assert_array_equal(analysis.categories(pairs), expected)
            for bad in (pairs.astype(float), pairs.reshape((9, 9)), np.array([81], dtype=np.uint8)):
                with self.assertRaises(ValueError):
                    analysis.categories(bad)

    unittest.main(argv=[sys.argv[0], "Native"])
elif __name__ == "__main__":
    unittest.main()
