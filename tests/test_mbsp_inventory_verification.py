"""Independent saved-snapshot and trust-boundary checks; no live HTTP."""

import copy
import errno
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import urllib.parse

from test_mbsp_inventory_acquisition import fixtures
from tools import acquire_mbsp_inventory as acquisition


ROOT = Path(__file__).resolve().parents[1]
BASE = (
    "https://spatial.infrastructure.gov.au/server/rest/services/"
    "Mobile_Black_Spot_Program_Funded/MapServer/1"
)


def request_url(**parameters):
    """Independently describe the fixed public request contract."""
    return BASE + "/query?" + urllib.parse.urlencode({
        "where": "State='QLD'", **parameters, "f": "json",
    })


COUNT = request_url(returnCountOnly="true")
IDS = request_url(returnIdsOnly="true")
INDEX = request_url(
    outFields="OBJECTID,MBSP_ID,State", returnGeometry="false",
    orderByFields="MBSP_ID,OBJECTID", resultRecordCount="2000",
)
REQUESTS = (
    ("layer", BASE + "?f=json"),
    ("terms", BASE + "/iteminfo?f=json"),
    ("count_before", COUNT), ("ids_before", IDS), ("index_before", INDEX),
    ("features", request_url(
        outFields="*", returnGeometry="true", outSR="4326",
        orderByFields="MBSP_ID,OBJECTID", resultRecordCount="2000",
    )),
    ("index_after", INDEX), ("ids_after", IDS), ("count_after", COUNT),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def independently_authored_snapshot(directory):
    """Write a known two-site v1 snapshot without invoking acquisition."""
    directory.mkdir()
    source = fixtures()
    source["features"]["features"][1]["attributes"].update(
        Site_Status="In Progress", Completion_Date=None,
    )
    snapshots = []
    for ordinal, (name, url) in enumerate(REQUESTS):
        raw = (json.dumps(source[name], indent=1) + "\n").encode()
        (directory / (name + ".json")).write_bytes(raw)
        snapshots.append({
            "path": name + ".json", "url": url,
            "retrieved_at": f"2026-12-15T23:30:{ordinal:02d}Z",
            "byte_count": len(raw), "sha256": digest(raw),
        })
    receipt = {
        "format": "mbsp_qld_inventory_acquisition_v1",
        "phase": "online source preparation; offline native import not run",
        "scope": "Queensland MBSP-funded sites only",
        "selection": "State='QLD'", "record_count": 2,
        "object_ids": [12, 37],
        "funded_site_ids": ["MBSP-QLD-034", "MBSP5-QLD-014"],
        "completeness": (
            "count, object IDs and funded-site identities agree before and "
            "after geometry query"
        ),
        "source_crs": "EPSG:4326", "geometry_type": "Point",
        "licence": "CC-BY-4.0", "terms_url": BASE + "/iteminfo?f=json",
        "rights_admission": (
            "exact iteminfo retained; downstream source review required"
        ),
        "publisher_attribution": None,
        "complete_network_inventory": False,
        "untreated_controls_established": False,
        "operational_timing_inferred": False,
        "limitations": [
            "Current MBSP membership is not a historical network inventory.",
            "Complete and Completion_Date do not establish first service.",
            "Separate source requests are not a transactional server snapshot.",
            "Native area assignment and WGS84 transformation are not run here.",
            "Publisher suitability at 1:500,000 is not metre accuracy.",
        ],
        "snapshots": snapshots,
    }
    raw = (json.dumps(receipt, indent=2) + "\n").encode()
    (directory / "qualification.json").write_bytes(raw)
    return receipt, digest(raw)


class InventoryVerificationTests(unittest.TestCase):
    """Require the external anchor, source replay and a read-only boundary."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.input = self.root / "inventory"
        self.receipt, self.expected = independently_authored_snapshot(self.input)

    def verifier(self):
        # A missing implementation fails each behaviour, rather than treating
        # a missing CLI as successful refusal for an invalid source.
        return importlib.import_module("tools.verify_mbsp_inventory")

    def verify(self, expected=None, directory=None):
        return self.verifier().verify_inventory(
            self.input if directory is None else directory,
            self.expected if expected is None else expected,
        )

    def reset(self):
        if self.input.is_symlink():
            self.input.unlink()
        elif self.input.exists():
            shutil.rmtree(self.input)
        self.receipt, self.expected = independently_authored_snapshot(self.input)

    def retag_receipt(self):
        raw = (json.dumps(self.receipt, indent=2) + "\n").encode()
        (self.input / "qualification.json").write_bytes(raw)
        return digest(raw)

    def replace_source(self, name, value):
        raw = value if isinstance(value, bytes) else json.dumps(value).encode()
        (self.input / (name + ".json")).write_bytes(raw)
        snapshot = next(x for x in self.receipt["snapshots"]
                        if x["path"] == name + ".json")
        snapshot.update(byte_count=len(raw), sha256=digest(raw))
        return self.retag_receipt()

    def hash_inputs(self):
        return {p.name: digest(p.read_bytes()) for p in self.input.iterdir()}

    def test_valid_snapshot_is_read_only_and_never_calls_network_or_acquisition(self):
        verifier = self.verifier()
        before = self.hash_inputs()
        original_open = os.open

        def read_only_open(path, flags, *args, **kwargs):
            self.assertFalse(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT
                                      | os.O_TRUNC | os.O_APPEND))
            return original_open(path, flags, *args, **kwargs)

        forbidden = AssertionError("verification must not acquire or write")
        with mock.patch.object(acquisition, "_fetch", side_effect=forbidden), \
                mock.patch.object(acquisition, "acquire_inventory",
                                  side_effect=forbidden), \
                mock.patch("urllib.request.build_opener", side_effect=forbidden), \
                mock.patch("urllib.request.urlopen", side_effect=forbidden), \
                mock.patch.object(Path, "write_bytes", side_effect=forbidden), \
                mock.patch.object(Path, "write_text", side_effect=forbidden), \
                mock.patch.object(Path, "mkdir", side_effect=forbidden), \
                mock.patch.object(verifier.os, "open", side_effect=read_only_open):
            result = self.verify()
        self.assertEqual(self.hash_inputs(), before)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["record_count"], 2)
        self.assertEqual(result["qualification_sha256"], self.expected)
        self.assertEqual(result["verified_file_count"], 10)
        self.assertEqual(len(result["verified_files"]), 10)
        for flag in ("complete_network_inventory", "untreated_controls_established",
                     "operational_timing_inferred"):
            self.assertIs(result[flag], False)
        self.assertEqual(result["network_requests"], 0)
        self.assertEqual(result["input_files_written"], 0)
        features = json.loads((self.input / "features.json").read_bytes())
        self.assertIsNone(features["features"][1]["attributes"]["Completion_Date"])

    def test_receipt_hash_is_checked_before_json_parsing_or_source_reads(self):
        (self.input / "qualification.json").write_bytes(b"{broken json")
        verifier = self.verifier()
        with mock.patch.object(verifier, "_parse_document",
                               side_effect=AssertionError("parsed before anchor")):
            with self.assertRaisesRegex(ValueError, "receipt SHA-256"):
                self.verify()

    def test_missing_or_malformed_external_digest_is_rejected(self):
        for value in ("", None, 17, "a" * 63, "g" * 64, "a" * 64 + "\n"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "expected.*SHA-256"):
                    self.verifier().verify_inventory(self.input, value)

    def test_uppercase_external_digest_has_the_same_identity(self):
        self.assertEqual(self.verify(expected=self.expected.upper())["status"],
                         "verified")

    def test_coherently_rehashed_replacement_cannot_replace_original_trust_anchor(self):
        features = json.loads((self.input / "features.json").read_bytes())
        features["features"][0]["geometry"]["x"] += 0.01
        new_digest = self.replace_source("features", features)
        self.assertNotEqual(new_digest, self.expected)
        with self.assertRaisesRegex(ValueError, "receipt SHA-256"):
            self.verify()

    def test_unchanged_receipt_cannot_accept_modified_source_bytes(self):
        path = self.input / "features.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "byte count|SHA-256"):
            self.verify()

    def test_missing_response_fails_without_changing_other_files(self):
        (self.input / "index_after.json").unlink()
        before = self.hash_inputs()
        with self.assertRaises((ValueError, OSError)):
            self.verify()
        self.assertEqual(self.hash_inputs(), before)

    def test_exact_v1_top_level_fields_and_format_are_required(self):
        for change in ("missing", "extra", "version", "phase"):
            with self.subTest(change=change):
                self.reset()
                if change == "missing":
                    del self.receipt["rights_admission"]
                elif change == "extra":
                    self.receipt["invented_assurance"] = True
                else:
                    self.receipt["format" if change == "version" else "phase"] = "other"
                with self.assertRaisesRegex(ValueError, "receipt|qualification"):
                    self.verify(expected=self.retag_receipt())

    def test_missing_duplicate_extra_and_reordered_descriptors_are_rejected(self):
        for change in ("missing", "duplicate", "extra", "reorder"):
            with self.subTest(change=change):
                self.reset()
                rows = self.receipt["snapshots"]
                if change == "missing":
                    rows.pop()
                elif change == "duplicate":
                    rows[-1] = copy.deepcopy(rows[0])
                elif change == "extra":
                    rows.append(copy.deepcopy(rows[0]))
                else:
                    rows.reverse()
                with self.assertRaisesRegex(ValueError, "snapshot|descriptor"):
                    self.verify(expected=self.retag_receipt())

    def test_descriptor_paths_and_urls_cannot_change_or_escape(self):
        for key, value in (
            ("path", "../layer.json"), ("path", "/tmp/layer.json"),
            ("path", "nested/layer.json"), ("path", "layer.json/"),
            ("url", BASE + "?f=pjson"), ("url", "https://example.org/layer"),
            ("url", BASE + "/query?where=1%3D1&f=json"),
        ):
            with self.subTest(key=key, value=value):
                self.reset()
                self.receipt["snapshots"][0][key] = value
                with self.assertRaisesRegex(ValueError, "snapshot|descriptor"):
                    self.verify(expected=self.retag_receipt())

    def test_descriptor_exact_keys_counts_and_digests_are_required(self):
        for change in ("extra", "missing", "float_count", "bool_count",
                       "negative_count", "large_count", "digest"):
            with self.subTest(change=change):
                self.reset()
                row = self.receipt["snapshots"][0]
                if change == "extra":
                    row["extra"] = False
                elif change == "missing":
                    del row["byte_count"]
                elif change == "digest":
                    row["sha256"] = "not-a-digest"
                else:
                    row["byte_count"] = {
                        "float_count": float(row["byte_count"]),
                        "bool_count": True, "negative_count": -1,
                        "large_count": acquisition.MAX_BYTES + 1,
                    }[change]
                with self.assertRaisesRegex(ValueError, "snapshot|descriptor"):
                    self.verify(expected=self.retag_receipt())

    def test_retrieval_timestamps_require_valid_explicit_utc(self):
        for value in (None, 12, "yesterday", "2026-12-15T23:30:00",
                      "2026-02-30T23:30:00Z", "2026-12-15T23:30:00+10:00"):
            with self.subTest(value=value):
                self.reset()
                self.receipt["snapshots"][0]["retrieved_at"] = value
                with self.assertRaisesRegex(ValueError, "timestamp|retrieved_at"):
                    self.verify(expected=self.retag_receipt())

    def test_flags_cannot_be_true_zero_or_null_even_with_candidate_hash(self):
        for flag in ("complete_network_inventory", "untreated_controls_established",
                     "operational_timing_inferred"):
            for value in (True, 0, 0.0, None, "false"):
                with self.subTest(flag=flag, value=value):
                    self.reset()
                    self.receipt[flag] = value
                    with self.assertRaisesRegex(ValueError, flag):
                        self.verify(expected=self.retag_receipt())

    def test_equal_float_counts_and_ids_do_not_pass_integer_contract(self):
        for key, value in (
            ("record_count", 2.0), ("object_ids", [12.0, 37]),
            ("object_ids", [37, 12]),
            ("funded_site_ids", ["MBSP-QLD-999", "MBSP5-QLD-014"]),
        ):
            with self.subTest(key=key, value=value):
                self.reset()
                self.receipt[key] = value
                with self.assertRaisesRegex(ValueError, key):
                    self.verify(expected=self.retag_receipt())

    def test_all_derived_receipt_fields_are_rechecked(self):
        changes = {
            "scope": "All mobile networks", "selection": "1=1",
            "completeness": "trust the receipt", "source_crs": "EPSG:7844",
            "geometry_type": "Polygon", "licence": "unrestricted",
            "terms_url": "https://example.org/terms",
            "rights_admission": "publication authorised",
            "publisher_attribution": "invented attribution",
            "limitations": [],
        }
        for key, value in changes.items():
            with self.subTest(key=key):
                self.reset()
                self.receipt[key] = value
                with self.assertRaisesRegex(ValueError, key):
                    self.verify(expected=self.retag_receipt())

    def test_publisher_attribution_is_nullable_text_even_if_source_rehashed(self):
        terms = json.loads((self.input / "terms.json").read_bytes())
        terms["accessInformation"] = {"unreviewed": "structured attribution"}
        self.receipt["publisher_attribution"] = terms["accessInformation"]
        with self.assertRaisesRegex(ValueError, "publisher_attribution"):
            self.verify(expected=self.replace_source("terms", terms))

    def test_rehashing_does_not_hide_source_count_or_identity_drift(self):
        for name, change in (
            ("count_after", {"count": 3}),
            ("ids_after", {"objectIdFieldName": "OBJECTID", "objectIds": [12, 99]}),
        ):
            with self.subTest(name=name):
                self.reset()
                with self.assertRaisesRegex(ValueError, "count|object ID"):
                    self.verify(expected=self.replace_source(name, change))
        self.reset()
        changed = json.loads((self.input / "index_after.json").read_bytes())
        changed["features"][0]["attributes"]["MBSP_ID"] = "MBSP-QLD-999"
        with self.assertRaisesRegex(ValueError, "site identity"):
            self.verify(expected=self.replace_source("index_after", changed))

    def test_rehashing_does_not_hide_geometry_crs_or_rights_failure(self):
        for kind in ("geometry", "crs", "rights", "truncation"):
            with self.subTest(kind=kind):
                self.reset()
                name = "terms" if kind == "rights" else "features"
                changed = json.loads((self.input / (name + ".json")).read_bytes())
                if kind == "geometry":
                    changed["features"][0]["geometry"]["x"] = 181
                elif kind == "crs":
                    changed["spatialReference"]["wkid"] = 7844
                elif kind == "rights":
                    changed["licenseInfo"] = "Public download"
                else:
                    changed["exceededTransferLimit"] = True
                with self.assertRaisesRegex(ValueError, "coordinate|CRS|licence|transfer"):
                    self.verify(expected=self.replace_source(name, changed))

    def test_duplicate_source_json_keys_are_rejected_after_valid_hash(self):
        anchor = self.replace_source("count_before", b'{"count":2,"count":2}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            self.verify(expected=anchor)

    def test_duplicate_receipt_json_keys_are_rejected_after_valid_hash(self):
        raw = (self.input / "qualification.json").read_bytes()
        raw = raw.replace(b'"record_count": 2,', b'"record_count": 2,"record_count": 2,')
        (self.input / "qualification.json").write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            self.verify(expected=digest(raw))

    def test_nonfinite_literals_and_exponent_overflow_in_unused_source_are_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity", "1e400", "-1e400"):
            with self.subTest(value=value):
                self.reset()
                raw = (self.input / "layer.json").read_bytes().rstrip()
                raw = raw[:-1] + b',"unused":{"nested":[' + value.encode() + b']}}'
                with self.assertRaisesRegex(ValueError, "non-finite"):
                    self.verify(expected=self.replace_source("layer", raw))

    def test_nonfinite_receipt_number_is_rejected_after_valid_hash(self):
        raw = (self.input / "qualification.json").read_bytes()
        raw = raw.replace(b'"record_count": 2,', b'"record_count": 1e400,')
        (self.input / "qualification.json").write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "non-finite"):
            self.verify(expected=digest(raw))

    def test_malformed_or_nonobject_source_json_is_rejected(self):
        for raw in (b"{", b"[]", b"null", b"\xff"):
            with self.subTest(raw=raw):
                self.reset()
                with self.assertRaises(ValueError):
                    self.verify(expected=self.replace_source("count_before", raw))

    def test_empty_and_oversized_files_are_bounded_before_parse(self):
        for filename in ("qualification.json", "features.json"):
            for raw in (b"", b" " * (acquisition.MAX_BYTES + 1)):
                with self.subTest(filename=filename, length=len(raw)):
                    self.reset()
                    (self.input / filename).write_bytes(raw)
                    with self.assertRaisesRegex(ValueError, "bound|empty|size"):
                        self.verify(expected=digest(raw) if filename ==
                                    "qualification.json" else self.expected)

    @unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "requires POSIX no-follow IO")
    def test_receipt_and_response_symlinks_are_refused(self):
        for filename in ("qualification.json", "features.json"):
            with self.subTest(filename=filename):
                self.reset()
                path = self.input / filename
                target = self.root / ("outside-" + filename)
                target.write_bytes(path.read_bytes())
                path.unlink()
                path.symlink_to(target)
                with self.assertRaisesRegex(ValueError, "regular|symlink"):
                    self.verify()

    @unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "requires POSIX no-follow IO")
    def test_inventory_and_ancestor_directory_symlinks_are_refused(self):
        link = self.root / "alias"
        link.symlink_to(self.input, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "directory|symlink"):
            self.verify(directory=link)
        parent_link = self.root / "ancestor"
        parent_link.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "directory|symlink"):
            self.verify(directory=parent_link / "inventory")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX FIFO")
    def test_nonregular_inputs_fail_without_opening_or_blocking(self):
        verifier = self.verifier()
        for kind in ("fifo", "directory"):
            with self.subTest(kind=kind):
                self.reset()
                target = self.input / "features.json"
                target.unlink()
                os.mkfifo(target) if kind == "fifo" else target.mkdir()
                original_open = os.open

                def guard(path, flags, *args, **kwargs):
                    self.assertNotEqual(path, "features.json",
                                        "nonregular input must fail before open")
                    return original_open(path, flags, *args, **kwargs)

                with mock.patch.object(verifier.os, "open", side_effect=guard):
                    with self.assertRaisesRegex(ValueError, "regular"):
                        self.verify()

    def test_input_change_during_verification_is_detected(self):
        verifier = self.verifier()
        parse = verifier._parse_document
        source = (self.input / "features.json").read_bytes()

        def changed_after_read(raw):
            if raw == source:
                (self.input / "features.json").write_bytes(raw + b" ")
            return parse(raw)

        with mock.patch.object(verifier, "_parse_document",
                               side_effect=changed_after_read):
            with self.assertRaisesRegex(ValueError, "changed"):
                self.verify()

    def test_file_to_directory_race_closes_unadopted_descriptor(self):
        verifier = self.verifier()
        original_open = os.open
        opened = []

        def replaced_before_open(path, flags, *args, **kwargs):
            if path == "features.json":
                target = self.input / "features.json"
                target.unlink()
                target.mkdir()
                descriptor = original_open(path, flags, *args, **kwargs)
                opened.append(descriptor)
                return descriptor
            return original_open(path, flags, *args, **kwargs)

        descriptors = "/proc/self/fd" if Path("/proc/self/fd").is_dir() else "/dev/fd"
        before = len(os.listdir(descriptors))
        try:
            with mock.patch.object(verifier.os, "open",
                                   side_effect=replaced_before_open):
                with self.assertRaises((ValueError, OSError)):
                    self.verify()
            self.assertTrue(opened, "the post-stat replacement must be opened")
            for descriptor in opened:
                with self.assertRaises(OSError) as closed:
                    os.fstat(descriptor)
                self.assertEqual(closed.exception.errno, errno.EBADF)
            self.assertEqual(len(os.listdir(descriptors)), before,
                             "refused input leaked an unadopted descriptor")
        finally:
            # Keep the failing regression from leaking into another test.
            for descriptor in opened:
                try:
                    os.close(descriptor)
                except OSError:
                    pass

    def test_cli_requires_anchor_and_has_machine_readable_success(self):
        command = [sys.executable, "-I", "-B", str(ROOT / "tools/verify_mbsp_inventory.py"),
                   "--input", str(self.input)]
        missing = subprocess.run(command, text=True, capture_output=True, check=False)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("--expected-receipt-sha256", missing.stderr)
        success = subprocess.run(
            [*command, "--expected-receipt-sha256", self.expected],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(success.returncode, 0, success.stderr)
        self.assertEqual(json.loads(success.stdout)["status"], "verified")
        self.assertEqual(success.stderr, "")
        rejected = subprocess.run(
            [*command, "--expected-receipt-sha256", "0" * 64],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(rejected.returncode, 1)
        self.assertEqual(rejected.stdout, "")
        self.assertIn("verification failed", rejected.stderr)


if __name__ == "__main__":
    unittest.main()
