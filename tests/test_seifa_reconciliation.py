import hashlib
import tempfile
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import seifa_reconciliation as r


def row(code, name, scored, excluded):
    return (code, name, name) + tuple([scored] + [0]*33 + [excluded]) * 4


def fixture():
    return [row(10101, 'Example A', 100, 5), row(10102, 'Example B', 50, 0),
            row(10000, 'New South Wales', 150, 12), row(None, 'Australia', 150, 12)]


class ReconciliationTests(unittest.TestCase):
    def test_residual_is_not_allocated(self):
        report = r.reconcile(fixture(), {1: 2})
        self.assertEqual(report['national']['unallocated_population'], 7)
        self.assertEqual(report['national']['spatial_unscored'], 5)
        self.assertIsNone(report['residual_cause'])

    def test_permutations_and_residuals_preserve_scored_counts(self):
        from itertools import permutations
        for excluded in (0, 1, 7, 1000):
            rows = fixture()[:2] + [row(10000, "New South Wales", 150, 5 + excluded),
                                    row(None, "Australia", 150, 5 + excluded)]
            for order in permutations(rows):
                result = r.reconcile(order, {1: 2})
                for values in result["national_by_index"].values():
                    self.assertEqual(values["scored"], 150)
                    self.assertEqual(values["spatial_unscored"], 5)
                    self.assertEqual(values["unallocated_population"], excluded)
                self.assertIs(result["allocated_to_areas"], False)

    def test_missing_area_rejected(self):
        with self.assertRaises(ValueError):
            r.reconcile(fixture()[1:], {1: 2})

    def test_duplicate_geography_rejected(self):
        rows = fixture()
        with self.assertRaises(ValueError):
            r.reconcile(rows + rows[:1], {1: 3})

    def test_scored_bin_mismatch_rejected_even_when_sum_agrees(self):
        rows = fixture()
        state = list(rows[2]); state[3] -= 1; state[4] += 1; rows[2] = tuple(state)
        with self.assertRaises(ValueError):
            r.reconcile(rows, {1: 2})

    def test_national_state_mismatch_rejected(self):
        rows = fixture(); rows[-1] = row(None, 'Australia', 150, 13)
        with self.assertRaises(ValueError):
            r.reconcile(rows, {1: 2})

    def test_negative_residual_rejected(self):
        rows = fixture(); rows[2] = row(10000, 'New South Wales', 150, 4); rows[3] = row(None, 'Australia', 150, 4)
        with self.assertRaises(ValueError):
            r.reconcile(rows, {1: 2})

    def test_cross_index_residual_difference_rejected(self):
        rows = fixture()
        for i in (2, 3):
            v = list(rows[i]); v[72] += 1; rows[i] = tuple(v)
        with self.assertRaises(ValueError):
            r.reconcile(rows, {1: 2})

    def test_missing_or_invalid_counts_rejected(self):
        for value in (None, True, -1, 0.5, '1'):
            rows = fixture(); v = list(rows[0]); v[3] = value; rows[0] = tuple(v)
            with self.subTest(value=value), self.assertRaises(ValueError):
                r.reconcile(rows, {1: 2})

    def test_missing_or_duplicate_national_rejected(self):
        rows = fixture()
        for data in (rows[:-1], rows + rows[-1:]):
            with self.assertRaises(ValueError):
                r.reconcile(data, {1: 2})

    def test_malformed_code_rejected(self):
        rows = fixture(); v = list(rows[0]); v[0] = 10101.0; rows[0] = tuple(v)
        with self.assertRaises(ValueError):
            r.reconcile(rows, {1: 2})

    def test_source_bytes_and_terms_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / 'terms.html'
            data = b'allowed'
            identity = (p.name, len(data), hashlib.sha256(data).hexdigest())
            with self.assertRaises(OSError):
                r.locked_bytes(root, identity)
            p.write_bytes(data)
            self.assertEqual(r.locked_bytes(root, identity), data)
            p.write_bytes(b'altered')
            with self.assertRaises(ValueError):
                r.locked_bytes(root, identity)

    def test_nested_symlink_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'actual' / 'nested').mkdir(parents=True)
            (root / 'actual' / 'nested' / 'data').write_bytes(b'x')
            (root / 'alias').symlink_to(root / 'actual', target_is_directory=True)
            with self.assertRaises(ValueError):
                r.locked_bytes(root, ('alias/nested/data', 1, hashlib.sha256(b'x').hexdigest()))

    def test_state_name_must_match_code(self):
        rows = fixture(); rows[2] = row(10000, 'Victoria', 150, 12)
        with self.assertRaises(ValueError):
            r.reconcile(rows, {1: 2})

    def test_national_bins_retained(self):
        report = r.reconcile(fixture(), {1: 2})
        self.assertEqual(report['national_scored_bins']['IRSD'], [150] + [0]*33)

    def test_regional_support_verified_before_national(self):
        rows = [row(c, name, 47300, 280) for c, name in r.FNQ.items()]
        first = list(rows[0]); first[3] += 495; first[37] += 33; rows[0] = tuple(first)
        result = r.verify_fnq(rows)
        self.assertEqual(result['population'], 286008)
        with self.assertRaises(ValueError):
            r.verify_fnq(rows[1:])
        with self.assertRaises(ValueError):
            r.verify_fnq(rows + rows[:1])
        changed = list(rows[0]); changed[2] = 'wrong name'
        with self.assertRaises(ValueError):
            r.verify_fnq([tuple(changed)] + rows[1:])


if __name__ == '__main__':
    unittest.main()
