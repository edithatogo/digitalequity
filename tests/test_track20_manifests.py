# SPDX-License-Identifier: Apache-2.0
"""Exercise the closed JSON shapes separately from the native byte comparisons."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / "conductor/verification/maintenance-repair-20261220/track15-current-source.json"
FLOW = ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"
STATEFUL_FLOW = ROOT / ".github/workflows/track20-kairos-stateful-receiving.yml"
STATEFUL_SCHEMA = ROOT / "tests/interop/kairos-stateful.schema.json"
STATEFUL_PINS = ROOT / "conductor/verification/track20-kairos-stateful-20261230/source-forward-v1.json"

# Number of combinations of direction, operation, provider, design,
# output type or hold and the reviewed protocol version for each.
CONTRACTS = {
    "bounds": (2, 1),
    "bounds-known": (2, 2),
    "cohort": (2, 1),
    "conditional": (2, "dhe.moderndid.conditional.v1"),
    "dapane-exchange": (6, "dhe.dapane.exchange.v1"),
    "diary": (1, 1),
    "dispatch": (2, "dhe.kairos.dispatch.v1"),
    "draws": (1, 1),
    "flci": (2, 3),
    "households": (16, "dhe.household.exchange.v1"),
    "innovate-exchange": (8, "dhe.innovate.exchange.v1"),
    "mars": (2, 1),
    "mars-fit": (2, 1),
    "mars-study04": (2, 1),
    "occupancy": (4, 1),
    "paignia-exchange": (6, "dhe.paignia.exchange.v1"),
    "populate-exchange": (4, "dhe.populate.exact-allocation.v1"),
    "risk-clocks": (1, "dhe.kairos.clock.v1"),
    "schedules": (2, "dhe.kairos.schedule.v1"),
    "sequential-exchange": (4, "dhe.voiage.sequential.v1"),
    "voiage-exchange": (8, "dhe.voiage.exchange.v1"),
}
SILVER = {"cohort", "diary", "draws", "households", "populate-exchange"}
UNHELD = {"diary", "draws", "occupancy"}


def filename(name):
    folder = "frontier" if name.endswith("-exchange") else "tests/interop"
    return f"{folder}/{name}.schema.json"


def options(key, rule):
    if "const" in rule:
        return [rule["const"]]
    if "enum" in rule:
        return rule["enum"]
    if key == "public_promotion_hold":
        return [False, True]
    if key == "strata":
        return [[dict(stratum_id=f"sX{i}", area_id=f"X{i}", age_group=("child", "adult")[i % 2],
                      count=25) for i in range(4)]]
    if key == "metadata":
        return [{}]
    if rule.get("type") == "integer":
        return [rule.get("minimum", 1)]
    if key.endswith("_sha256"):
        # A shape probe, never a claim about bytes or provider output.
        return ["c"*64]
    raise ValueError(f"unreviewed field {key}")


def fixtures(name, schema):
    for branch in schema.get("oneOf", [{}]):
        rules = schema["properties"] | branch.get("properties", {})
        for values in product(*(options(k, v) for k, v in rules.items())):
            row = dict(zip(rules, values, strict=True))
            if row.get("role") == "request":
                if name == "conditional":
                    del row["request_sha256"]
                else:
                    row["request_sha256"] = None
                if name == "mars-fit":
                    row["models_sha256"] = None
                    row["ipc_sha256"] = schema["then"]["properties"]["ipc_sha256"]["const"]
            yield row


def version_key(row):
    return "version" if "version" in row else "schema_version"


INDEX = "e9ee722d8e6be5fdc13a69741e5d8ca47edb489fb558dd9823c3738db90493af"


class ManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validators = {}
        cls.rows = {}
        for name in sorted(CONTRACTS):
            spec = json.loads((ROOT / filename(name)).read_bytes())
            Draft202012Validator.check_schema(spec)
            cls.validators[name] = Draft202012Validator(spec)
            cls.rows[name] = list(fixtures(name, spec))

    def test_registered_files_are_pinned_and_trigger_the_provider_checks(self):
        pins = json.loads(PINS.read_bytes())["current_source_sha256"]
        forward = json.loads((ROOT / "conductor/verification/track20-upstream-receiving-20261230/source-forward-v2.json").read_bytes())
        pins.update({name: binding["current"] for name, binding in forward["source_sha256"].items()})
        selected = json.loads((ROOT / "conductor/verification/track20-mars-prediction-20261231/source-forward-v1.json").read_bytes())
        pins.update({name: binding["current"] for name, binding in selected["source_sha256"].items()})
        expected = {filename(name) for name in CONTRACTS}
        workflow = FLOW.read_text()
        files = {p.relative_to(ROOT).as_posix() for folder in ("frontier", "tests/interop")
                 for p in (ROOT / folder).glob("*.schema.json")}
        selected_path = "frontier/mars-prediction.schema.json"
        # The stateful protocol has its own nested identity/artifact contract and
        # provider job. Keep the historical 21-schema shape product unchanged.
        stateful = STATEFUL_SCHEMA.relative_to(ROOT).as_posix()
        self.assertEqual(files, expected | {selected_path, stateful})
        binding = json.loads(STATEFUL_PINS.read_bytes())["source_sha256"][stateful]
        self.assertEqual(binding["current"], sha256(STATEFUL_SCHEMA.read_bytes()).hexdigest())
        self.assertIn(f"      - '{stateful}'", STATEFUL_FLOW.read_text())
        self.assertIn("python -I -B tests/test_track20_kairos_stateful.py", STATEFUL_FLOW.read_text())
        stateful_schema = json.loads(STATEFUL_SCHEMA.read_bytes())
        Draft202012Validator.check_schema(stateful_schema)
        self.assertIs(stateful_schema["additionalProperties"], False)
        for path in expected:
            self.assertEqual(pins[path], sha256((ROOT / path).read_bytes()).hexdigest())
            self.assertIn(f"      - '{path}'", workflow)
            schema = json.loads((ROOT / path).read_bytes())
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
            self.assertIs(schema["additionalProperties"], False)
        schema = json.loads((ROOT / selected_path).read_bytes())
        Draft202012Validator.check_schema(schema)
        self.assertEqual(schema["properties"]["schema_version"]["const"], "dhe.mars.grouped_prediction.v1")
        self.assertIs(schema["additionalProperties"], False)
        self.assertIs(schema["properties"]["public_promotion_hold"]["const"], True)
        self.assertIs(schema["properties"]["publication_authorised"]["const"], False)
        self.assertEqual(pins[selected_path], sha256((ROOT / selected_path).read_bytes()).hexdigest())
        self.assertIn(f"      - '{selected_path}'", (ROOT / ".github/workflows/track20-mars-prediction.yml").read_text())

    def test_every_leg_matches_only_its_own_schema(self):
        index = []
        pairs = 0
        for name, rows in self.rows.items():
            total, version = CONTRACTS[name]
            self.assertEqual(len(rows), total)
            for row in rows:
                self.assertEqual(row[version_key(row)], version)
                for other, validator in self.validators.items():
                    if other == name:
                        validator.validate(row)
                    else:
                        self.assertFalse(validator.is_valid(row), (name, other))
                        pairs += 1
                index.append((name, version, row.get("role", row.get("direction", "")),
                              row.get("method", ""), row.get("provider", ""),
                              row.get("output_schema", ""), row.get("seed", 0), row.get("rows", 0),
                              row["public_promotion_hold"], row["medallion_layer"], row.get("protected", False)))
        self.assertEqual((len(index), len(set(index)), pairs), (79, 79, 1580))
        raw = json.dumps(index, separators=(",", ":")).encode()
        self.assertEqual(sha256(raw).hexdigest(), INDEX)

    def test_every_field_is_needed_on_its_branch(self):
        removed = 0
        for name, rows in self.rows.items():
            check = self.validators[name].is_valid
            for row in rows:
                for key in row:
                    copy = row.copy()
                    del copy[key]
                    self.assertFalse(check(copy), (name, key))
                    removed += 1
        self.assertEqual(removed, 1088)

    def test_governance_and_ipc_identity_cannot_be_changed_by_relabelling(self):
        layers = Counter()
        held = refused = 0
        for name, rows in self.rows.items():
            check = self.validators[name].is_valid
            for row in rows:
                layer = "silver" if name in SILVER else "gold"
                self.assertEqual(row["medallion_layer"], layer)
                self.assertEqual(row["epistemic_class"], "modelled_scenario")
                self.assertIs(row.get("publication_authorised", False), False)
                layers[layer] += 1
                flag = row["public_promotion_hold"]
                self.assertIs(type(flag), bool)
                held += flag
                if name != "cohort":
                    self.assertIs(flag, name not in UNHELD)
                    self.assertFalse(check(row | {"public_promotion_hold": not flag}))
                    refused += 1
                ipc = "input_sha256" if name == "occupancy" else "ipc_sha256"
                self.assertRegex(row[ipc], "^[a-f0-9]{64}$")
                for key, bad in (("medallion_layer", "bronze"), ("public_promotion_hold", "false"),
                                 ("epistemic_class", "empirical"), ("publication_authorised", True),
                                 (version_key(row), -1), (ipc, "invalid")):
                    self.assertFalse(check(row | {key: bad}), (name, key))
                    refused += 1
        self.assertEqual((layers, held, refused), ({"silver": 24, "gold": 55}, 72, 551))


def bindings():
    paths = [PINS, FLOW, STATEFUL_FLOW, STATEFUL_SCHEMA, STATEFUL_PINS,
             ROOT / "tests/test_track20_kairos_stateful.py", Path(__file__).resolve(),
             ROOT / "tests/interop/record_parity.sh",
             *(ROOT / filename(name) for name in CONTRACTS)]
    result = {}
    for path in paths:
        label = path.relative_to(ROOT).as_posix()
        content = path.read_bytes()
        if content != subprocess.check_output(["git", "show", "HEAD:" + label], cwd=ROOT):
            raise ValueError("uncommitted schema check inputs")
        result[label] = sha256(content).hexdigest()
    return result


def report():
    if sys.version_info[:3] != (3, 15, 1) or not sys.flags.isolated:
        raise ValueError("use isolated consumer Python 3.15.1")
    files = bindings()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ManifestTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if (not result.wasSuccessful() or result.testsRun != 4 or result.skipped
            or result.expectedFailures or files != bindings()):
        raise SystemExit("incomplete manifest comparison")
    evidence = dict(status="passed", scope="local_schema_shapes", source_sha256=files,
                    consumer_revision=subprocess.check_output(
                        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                    consumer_python="3.15.1", index_sha256=INDEX, tests=result.testsRun,
                    schemas=len(CONTRACTS), shapes=sum(len(rows) for rows in ManifestTests.rows.values()),
                    schema_inventory_files=len(CONTRACTS) + 1,
                    dedicated_schema_contracts=[STATEFUL_SCHEMA.relative_to(ROOT).as_posix()],
                    silver=24, gold=55, held=72, cross_schema_denials=1580,
                    missing_field_denials=1088, changed_field_denials=551, synthetic=True,
                    native_payloads_checked=False, empirical_admission=False, public_promotion_hold=True,
                    publication_authorised=False, care_approval=False, mirror_retired=False,
                    track_11_causal_status="not_estimable", track_11_economic_status="not_estimable")
    raw = (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode()
    print("Checked provider manifests", sha256(raw).hexdigest(), INDEX, file=sys.stderr)
    sys.stdout.buffer.write(raw)


if __name__ == "__main__":
    if sys.argv[1:] == ["--receipt"]:
        report()
    else:
        unittest.main()
