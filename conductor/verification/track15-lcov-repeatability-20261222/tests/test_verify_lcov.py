"""Focused tests for read-only retained LCOV reconciliation."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_lcov import reconcile


ROOT = 'SF:/home/runner/work/digitalequity/digitalequity/'


def archive(path, lcov, *, extra=False):
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, 'w') as z:
        z.writestr('lcov.info', lcov)
        if extra:
            z.writestr('unexpected.txt', 'not an LCOV payload')
    raw = mem.getvalue()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest(), hashlib.sha256(lcov).hexdigest()


class RetainedCoverageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.lcov = ('%sbuild.rs\n'
                     'FN:1,main\nFNDA:1,main\nFNF:1\nFNH:1\n'
                     'DA:1,1\nDA:2,0\nLF:3\nLH:2\nBRF:0\nBRH:0\nend_of_record\n') % ROOT
        self.bytes = self.lcov.encode()

    def inputs(self, *, second=None, extra=False, corrupt=False):
        reports = []
        for i, content in enumerate((self.bytes, second or self.bytes)):
            target = self.root / f'artifact-{i}.zip'
            archive_sha, member_sha = archive(target, content, extra=extra and i == 1)
            if corrupt and i == 1:
                archive_sha = '0' * 64
            reports.append({'run_id': 1 + i, 'artifact_id': 101 + i,
                            'head_sha': chr(97 + i) * 40,
                            'zip': target.name,
                            'zip_sha256': archive_sha,
                            'lcov_sha256': member_sha})
        manifest = self.root / 'manifest.json'
        manifest.write_text(json.dumps({'observations': reports}))
        return manifest

    def test_distinct_archives_with_identical_payload_preserve_both_denominators(self):
        outcome = reconcile(self.inputs())
        self.assertTrue(outcome['payloads_identical'])
        self.assertEqual(outcome['native_summary'], {'LH': 2, 'LF': 3})
        self.assertEqual(outcome['unique_physical_da'], {'hits': 1, 'lines': 2})
        self.assertEqual(outcome['native_excess'], {'hits': 1, 'lines': 1})
        self.assertEqual(outcome['files_with_discrepancy'], 1)
        self.assertEqual(outcome['branch_coverage'], None)
        self.assertEqual(outcome['producer_cause'], 'unconfirmed')

    def test_wrong_archive_digest_refused_before_parsing(self):
        with self.assertRaisesRegex(ValueError, 'archive sha256 mismatch'):
            reconcile(self.inputs(corrupt=True))

    def test_extra_member_refused(self):
        with self.assertRaisesRegex(ValueError, 'expected only lcov.info'):
            reconcile(self.inputs(extra=True))

    def test_duplicate_physical_line_refused(self):
        bad = self.bytes.replace(b'DA:2,0', b'DA:1,0')
        with self.assertRaisesRegex(ValueError, 'duplicate DA'):
            reconcile(self.inputs(second=bad))

    def test_distinct_valid_payloads_report_not_identical_without_invented_cause(self):
        different = self.bytes.replace(b'DA:2,0', b'DA:2,1')
        out = reconcile(self.inputs(second=different))
        self.assertFalse(out['payloads_identical'])
        self.assertEqual(len(out['observations']), 2)
        self.assertEqual(out['producer_cause'], 'unconfirmed')

    def test_missing_manifest_field_refused(self):
        manifest = self.inputs()
        content = json.loads(manifest.read_text())
        del content['observations'][0]['zip_sha256']
        manifest.write_text(json.dumps(content))
        with self.assertRaisesRegex(ValueError, 'missing zip_sha256'):
            reconcile(manifest)

    def test_invalid_branch_denominator_does_not_become_zero_coverage(self):
        result = reconcile(self.inputs())
        self.assertIsNone(result['branch_coverage'])


if __name__ == '__main__':
    unittest.main()
