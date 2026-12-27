# SPDX-License-Identifier: Apache-2.0
"""Synthetic CKAN search envelopes. No outside access."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_broadband_reference as check


def package():
    code = "10000000-0000-4000-8000-000000000001"
    return dict(id=code, title="Measuring Broadband Australia - Test",
                private=False, state="active", type="dataset",
                organization=dict(title="Australian Competition and Consumer Commission", state="active"),
                num_resources=1, license_id="example-only", resources=[
                    dict(id="20000000-0000-4000-8000-000000000001", package_id=code,
                         url="https://example.invalid/dataset", state="active")])


def sample(*rows):
    return json.dumps(dict(success=True, result=dict(count=len(rows), results=rows))).encode()


class BroadbandReference(unittest.TestCase):
    def test_publisher_title_and_resource_are_only_a_lead(self):
        data = package()
        self.assertEqual(check.screen(sample(data)), dict(results=1, candidates=1,
                         resources=1, licence_identifier_present=True,
                         package_id_sha256=sha256(data["id"].encode()).hexdigest()))
        for change in (dict(title="Other broadband project"),
                       dict(title="Measuring Broadband Australians"),
                       dict(organization=dict(title="Local council", state="active")),
                       dict(resources=[], num_resources=0)):
            with self.subTest(fields=list(change)):
                result = check.screen(sample({**data, **change}))
                self.assertEqual(result["candidates"], 0)
                self.assertIsNone(result["resources"])
        self.assertEqual(check.screen(sample())["results"], 0)
        other = package()
        other["id"] = "10000000-0000-4000-8000-000000000002"
        other["resources"][0].update(package_id=other["id"], id="20000000-0000-4000-8000-000000000002")
        self.assertEqual(check.screen(sample(data, other)), dict(results=2, candidates=2, resources=None,
                         licence_identifier_present=None, package_id_sha256=None))
        data.pop("license_id")
        self.assertIs(check.screen(sample(data))["licence_identifier_present"], False)

    def test_no_partial_or_inconsistent_catalogue(self):
        row = package()
        good = sample(row)
        bad = [b"[]", b"not json", good.replace(b'true', b'1', 1),
               good.replace(b'"count": 1', b'"count": true'), good.replace(b'"count": 1', b'"count": 2'),
               good.replace(b'"count": 1', b'"count": 1, "count": 1'),
               good.replace(b'"count": 1', b'"count": 1, "errors": []'),
               good.replace(b'"title"', b'"n": 1e900, "title"', 1), sample(row, row)]
        for change in (dict(private=True), dict(private=0), dict(state="deleted"), dict(organization={}),
                       dict(id=""), dict(title=[]), dict(type="group"), dict(num_resources=True),
                       dict(num_resources=0), dict(resources=[None]), dict(license_id=7),
                       dict(resources=row["resources"]*2, num_resources=2)):
            bad.append(sample({**row, **change}))
        for change in (dict(package_id="unrelated"), dict(url=""), dict(id=0), dict(state="deleted")):
            bad.append(sample({**row, "resources": [{**row["resources"][0], **change}]}))
        for n, raw in enumerate(bad):
            with self.subTest(case=n), self.assertRaises(ValueError):
                check.screen(raw)

    def test_one_window_and_unique_versions(self):
        from uuid import UUID

        rows = []
        for n in range(1, 22):
            obj = package()
            obj["id"] = str(UUID(int=n))
            obj["resources"][0].update(id=str(UUID(int=500+n)), package_id=obj["id"])
            rows.append(obj)
        self.assertEqual(check.screen(sample(*rows[:20]))["candidates"], 20)
        with self.assertRaises(ValueError):
            check.screen(sample(*rows))
        a, b = rows[:2]
        b["resources"][0]["id"] = a["resources"][0]["id"]
        with self.assertRaises(ValueError):
            check.screen(sample(a, b))
        for raw in (sample(a).decode().encode("utf-16"),
                    sample(a).replace(b'"count": 1', b'"count": 1, "start": 1'),
                    sample(a).replace(b'"count": 1', b'"count": 1, "count_is_estimate": true'),
                    sample(a).replace(b'"count": 1', b'"count": 1, "truncated": true'),
                    sample(a).replace(b'"count": 1', b'"count": 1, "partial": true')):
            with self.subTest(body=sha256(raw).hexdigest()[:8]), self.assertRaises(ValueError):
                check.screen(raw)

    def test_explicit_continuations_and_conflicting_metadata(self):
        for place in ("top", "result", "package", "organisation", "resource"):
            for change in (dict(partial=True), dict(truncated=True), dict(has_more=True),
                           dict(previous="?start=0"), dict(next="?start=1"), dict(links=[{"rel": "next", "href": "?start=1"}]),
                           dict(count_is_estimate=True), dict(incomplete=True)):
                obj = json.loads(sample(package()))
                result = obj["result"]
                row = result["results"][0]
                target = {"top": obj, "result": result, "package": row,
                          "organisation": row["organization"], "resource": row["resources"][0]}
                target[place].update(change)
                with self.subTest(place=place, change=change), self.assertRaises(ValueError):
                    check.screen(json.dumps(obj).encode())
        for values in (dict(count=2), dict(count=True), dict(total=2), dict(offset=1),
                       dict(pagination={"total": 7}), dict(next_page=2), dict(page=2)):
            for top in (True, False):
                obj = json.loads(sample(package()))
                (obj if top else obj["result"]).update(values)
                with self.subTest(top=top, change=values), self.assertRaises(ValueError):
                    check.screen(json.dumps(obj).encode())

    def test_bytes_labels_and_identifiers(self):
        row = package()
        good = sample(row).decode()
        for fmt in ("utf-16-le", "utf-32-le", "utf-16-be", "utf-32-be"):
            with self.subTest(encoding=fmt), self.assertRaises(ValueError):
                check.screen(good.encode(fmt))
        for field in ("title", "license_id", "url"):
            for label in ("\x00", "\u200b", "\x00changed"):
                bad = package()
                (bad["resources"][0] if field == "url" else bad)[field] = label
                with self.subTest(field=field, label=repr(label)), self.assertRaises(ValueError):
                    check.screen(sample(bad))
        row["resources"][0]["id"] = row["id"]
        with self.assertRaises(ValueError):
            check.screen(sample(row))

    def test_nested_page_metadata(self):
        for field in ("page", "pages", "total_pages", "offset", "limit", "total", "start", "count",
                      "previous_page", "prev", "prev_page", "has_previous", "has_prev", "has_next_page",
                      "has_previous_page", "has_prev_page", "next_page_token", "previous_page_token",
                      "page_token", "continuation_token", "cursor", "next_cursor", "previous_cursor"):
            for level in range(3):
                row = package()
                (row, row["organization"], row["resources"][0])[level][field] = 2
                with self.subTest(level=level, field=field), self.assertRaises(ValueError):
                    check.screen(sample(row))

    def test_fixed_direct_query_and_notice_first(self):
        cmd = check.command(Path("response"))
        self.assertEqual(cmd[-2:], ["--", "https://data.gov.au/data/api/3/action/package_search?"
                                     "q=title%3A%22Measuring%20Broadband%20Australia%22&rows=20&start=0"])
        self.assertEqual(cmd[cmd.index("--max-redirs")+1], "0")
        self.assertNotIn("--location", cmd)
        self.assertEqual(cmd[cmd.index("--proto")+1], "=https")
        self.assertEqual(check.notice().url, "https://data.gov.au/about")
        with patch.object(check.intake, "MBS_LOCK", "0"*64), self.assertRaises(ValueError):
            check.notice()
        with patch.object(check.intake, "require_manual_main", side_effect=ValueError), \
                patch.object(subprocess, "run") as run, self.assertRaises(ValueError):
            check.fetch(Path("unused"))
        run.assert_not_called()

    def test_only_aggregate_receipts(self):
        with TemporaryDirectory() as directory:
            scratch = Path(directory)
            path = scratch/"receipt.json"

            def attempt(body, code, status, matched):
                def synthetic(dest):
                    dest.write_bytes(body)
                    return subprocess.CompletedProcess([], code, stdout=status)
                with patch.object(check.intake, "observe", return_value={"exact": matched}), \
                        patch.object(check, "fetch", side_effect=synthetic) as get:
                    rc = check.check(scratch, path, {})
                    self.assertEqual(get.call_count, int(matched))
                self.assertEqual(list(scratch.iterdir()), [path])
                raw = path.read_text()
                for value in ("example.invalid", "Commission", "example-only", package()["id"]):
                    self.assertNotIn(value, raw)
                receipt = json.loads(raw)
                for k in ("terms_exact", "source_exact", "publication_authorised",
                          "redistribution_authorised", "analytical_admission", "care_approval"):
                    self.assertIs(receipt[k], False)
                self.assertEqual(receipt["resource_requests"], 0)
                return rc, receipt

            ok = sample(package())
            rc, result = attempt(ok, 0, b"200", True)
            self.assertEqual((rc,result["status"]), (0, "catalogue_lead_only"))
            self.assertEqual(result["observations"][1]["observed_sha256"], sha256(ok).hexdigest())
            self.assertEqual(attempt(ok, 0, b"200", False)[1]["status"], "portal_notice_unverified")
            for body, code, status in ((ok, 0, b"302"), (ok, 1, b"200"), (ok, 0, b"200 "),
                                       (b"bad", 0, b"200"), (sample(), 0, b"200"),
                                       (ok+b" "*check.LIMIT, 0, b"200")):
                self.assertEqual(attempt(body, code, status, True)[0], 1)
