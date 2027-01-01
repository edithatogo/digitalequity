# SPDX-License-Identifier: Apache-2.0
"""Fresh synthetic qualification of the selected grouped prediction boundary."""
import argparse
from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import grouped_hinges as group
from frontier import mars_prediction as native
from frontier import outer_holdouts as outer

PIN = "53c8a6aa0655a2a5410e9e343a621964efd5737a"
TREE = "391f9fe7aac74f97d208bff7081baebe651f2702"
SOURCES = ("frontier/grouped_hinges.py", "frontier/outer_holdouts.py", "frontier/mars_prediction.py",
           "frontier/mars-prediction.schema.json", "frontier/provider_ipc.py",
           "frontier/quasi_experimental_frontier.py", "tests/test_track20_mars_prediction.py",
           "tests/verify_track20_mars_prediction.py", "docs/mars-prediction.md")
CONTROLS = (
    ("linear", (), (F(7, 3), F(-2, 5), F(3, 7), F(5, 11)), F(17, 13)),
    ("one_hinge", (F(57, 2),), (F(4, 3), F(-3, 4), F(5, 6), F(7, 8), F(11, 12)), F(0)),
    ("two_hinges", (F(13, 4), F(127, 2)),
     (F(-7, 2), F(2, 3), F(4, 5), F(6, 7), F(-8, 9), F(10, 11)), F(1, 7)))


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha256(encode(value)).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(raw, request=None):
    """Decode original bytes with two readers and a separate iterative tree parser."""
    import pyarrow as pa
    import polars as pl
    from jsonschema import Draft202012Validator

    line, ipc = raw.split(b"\n", 1)
    manifest = json.loads(line)
    Draft202012Validator(json.loads((ROOT / "frontier/mars-prediction.schema.json").read_bytes())).validate(manifest)
    require(line == encode(manifest) and sha256(ipc).hexdigest() == manifest["ipc_sha256"], "manifest bytes")
    require(ipc.endswith(b"\xff"*4+bytes(4)), "incomplete IPC stream")
    schema = pa.schema([pa.field("key", pa.string()), pa.field("kind", pa.string(), nullable=False),
                        pa.field("length", pa.int32()), pa.field("boolean", pa.bool_()),
                        pa.field("integer", pa.int64()), pa.field("real", pa.float64()),
                        pa.field("text", pa.string())])
    stream = pa.BufferReader(ipc)
    with pa.ipc.open_stream(stream) as reader:
        require(reader.schema.equals(schema, check_metadata=True), "Arrow schema changed")
        batches = list(reader.iter_batches_with_custom_metadata())
    require(len(batches) == 1 and batches[0][1] is None and stream.tell() == len(ipc), "IPC framing changed")
    batch = batches[0][0]
    batch.validate(full=True)
    frame = pl.read_ipc_stream(BytesIO(ipc))
    require(list(frame.schema.items()) == [("key", pl.String), ("kind", pl.String), ("length", pl.Int32),
            ("boolean", pl.Boolean), ("integer", pl.Int64), ("real", pl.Float64), ("text", pl.String)],
            "independent column types changed")
    records = frame.to_dicts()
    require(records == batch.to_pylist() and len(records) == manifest["rows"], "independent decoding changed")
    stack, result = [], None
    for index, row in enumerate(records):
        kind, key = row["kind"], row["key"]
        active = {"key": key, "kind": kind}
        if kind in ("object", "array"):
            size = row["length"]
            require(type(size) is int and size >= 0, "container length")
            value = {} if kind == "object" else []
            active["length"] = size
        elif kind == "null":
            value = None
        else:
            expected = {"boolean": bool, "integer": int, "real": float, "text": str}.get(kind)
            require(expected is not None and type(row[kind]) is expected, "scalar type")
            value = row[kind]
            require(kind != "real" or math.isfinite(value), "nonfinite scalar")
            active[kind] = value
        require(all(row[name] == active.get(name) for name in schema.names), "extraneous scalar value")
        if index == 0:
            require(key is None and kind == "object", "invalid root")
            result = value
        else:
            require(bool(stack), "extra tree record")
            parent, remaining = stack[-1]
            require(remaining > 0, "completed parent")
            if type(parent) is dict:
                require(type(key) is str and key not in parent, "duplicate or invalid object key")
                parent[key] = value
            else:
                require(key is None, "named array element")
                parent.append(value)
            stack[-1][1] -= 1
        if kind in ("object", "array") and size:
            stack.append([value, size])
        while stack and stack[-1][1] == 0:
            stack.pop()
    require(not stack and type(result) is dict and digest(result) == manifest["payload_sha256"], "tree digest")
    reference = result if request is None else request
    require(manifest["provider_revision"] == PIN and manifest["provider_tree"] == TREE
            and manifest["model_sha256"] == digest(reference["model"])
            and manifest["metadata_sha256"] == digest(reference["metadata"])
            and manifest["data_rows"] == len(reference["rows"])
            and manifest["native_library_sha256"] == reference["provider"]["native_library_sha256"],
            "detached payload identity")
    require(manifest["direction"] == ("request" if request is None else "reply")
            and manifest["request_sha256"] == (None if request is None else digest(request)), "reply identity")
    if request is not None:
        for key in ("model", "metadata", "quantities", "provider", "row_ids"):
            require(encode(result[key]) == encode(request[key]), "whole retained field changed")
        require(type(result["native_prediction_calls"]) is int and result["native_prediction_calls"] == 1
                and type(result["compiled_fit_calls"]) is int and result["compiled_fit_calls"] == 0, "method changed")
    return manifest, result


def oracle(rows, coefficients, knots):
    b, a, c, t, *hinges = coefficients
    values = []
    for x, context, year in rows:
        x, context, year = F(x), F(context), F(year)
        value = b + a*x + c*context + t*year
        for coefficient, knot in zip(hinges, knots, strict=True):
            if x > knot:
                value += coefficient*(x-knot)
        values.append(value)
    return values


def small_panel():
    years = (2020, 2021, 2022, 2023)
    areas = tuple(outer.Area(i, i % 5, (i*i+3) % 11 + 1, 20, 0, 0) for i in range(15))
    cells = tuple(outer.Cell(a.number, y, F(2*a.number+t),
                             700 - F(2*a.number+t) + 3*a.share + 2*t)
                  for a in areas for t, y in enumerate(years))
    return years, areas, cells


def without_receipts(value):
    if type(value) is dict:
        return {k: without_receipts(v) for k, v in value.items() if k != "prediction_validation"}
    if type(value) is tuple:
        return tuple(without_receipts(v) for v in value)
    if type(value) is list:
        return [without_receipts(v) for v in value]
    return value


def frozen(value):
    if isinstance(value, F):
        return {"fraction": [value.numerator, value.denominator]}
    if isinstance(value, dict):
        return {"entries": [[frozen(k), frozen(v)] for k, v in value.items()]}
    if isinstance(value, (tuple, list)):
        return [frozen(v) for v in value]
    return value


def source_identity():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    require(not git("diff", "--name-only", "HEAD"), "tracked consumer source is dirty")
    require(set(git("ls-files", *SOURCES).splitlines()) == set(SOURCES), "untracked qualification source")
    return dict(revision=git("rev-parse", "HEAD"), tree=git("rev-parse", "HEAD^{tree}"),
                source_sha256={p: sha256((ROOT / p).read_bytes()).hexdigest() for p in SOURCES})


def verify(args):
    import pyarrow as pa
    import polars as pl

    require(sys.version_info[:3] == (3, 15, 1) and pa.__version__ == "27.0.0"
            and pl.__version__ == "2.2.0", "qualified consumer runtime required")
    before = source_identity()
    options = dict(provider_root=args.provider_root.resolve(), provider_python=args.provider_python.absolute(),
                   provider_binary_sha256=args.provider_binary_sha256)
    output = args.output_dir
    (output / "calls").mkdir()
    calls, refusals, phase = [], [], "unassigned"
    real_run = subprocess.run

    def record(command, **kwargs):
        if "--worker" not in command:
            return real_run(command, **kwargs)
        folder = output / "calls" / f"{len(calls):03d}"
        folder.mkdir()
        (folder / "request.bin").write_bytes(kwargs["input"])
        entry = dict(case=phase, directory=str(folder.relative_to(output)), command=list(command))
        calls.append(entry)
        try:
            result = real_run(command, **kwargs)
        except subprocess.CalledProcessError as exc:
            (folder / "reply.bin").write_bytes(exc.stdout or b"")
            (folder / "stderr.log").write_bytes(exc.stderr or b"")
            entry.update(returncode=exc.returncode, exception=type(exc).__name__)
            (folder / "execution.json").write_bytes(encode(entry)+b"\n")
            raise
        except Exception as exc:
            entry.update(exception=type(exc).__name__, message=str(exc))
            (folder / "execution.json").write_bytes(encode(entry)+b"\n")
            raise
        (folder / "reply.bin").write_bytes(result.stdout)
        (folder / "stderr.log").write_bytes(result.stderr)
        entry.update(returncode=result.returncode)
        (folder / "execution.json").write_bytes(encode(entry)+b"\n")
        return result

    fixed = []
    with patch.object(subprocess, "run", side_effect=record):
        for phase, knots, coefficients, rss in CONTROLS:
            points = [F(0), F(1, 8), F(25, 2), F(50), F(199, 2), F(100)]
            points.extend(x for k in knots for x in (k-F(1, 64), k, k+F(1, 64)))
            support = [group.Row(i, i % 5, i % 4, x, F(i % 7, 7), None) for i, x in enumerate(points)]
            model = group.Fit(knots, coefficients, rss)
            original = group.export(model, support)
            if phase == "linear":
                original["protected_status"] = dict(status="suppressed_synthetic_marker", value=None, observed_zero=0)
                original["scientific_limitations"] = ["invented values only", "no empirical identification"]
                rows = [dict(access=float(p.access), context=float(p.context), year=float(p.year)) for p in support]
                _, receipt = native.predict(original, rows, **options)
                selected = dict(original, prediction_validation=receipt)
            else:
                selected = group.export(model, support, **options)
            require(without_receipts(selected) == original, "selected export changed source model")
            fixed.append(dict(case=phase, model_sha256=digest({k: original[k] for k in native.PREDICTIVE}),
                              validation=selected["prediction_validation"]))
        phase = "outer_holdouts"
        years, areas, cells = small_panel()
        locked = outer.freeze(years, areas, cells)
        baseline = outer.compare(years, areas, cells, locked=locked)
        selected = outer.compare(years, areas, cells, locked=locked, **options)
        require(without_receipts(selected) == baseline, "fitting, selection or exact scores changed")
        require(all(p.linear == p.selected == p.truth for p in selected["predictions"]),
                "exact affine application control changed")
        (output / "application-baseline.json").write_bytes(encode(frozen(baseline))+b"\n")
        (output / "application-selected.json").write_bytes(encode(frozen(selected))+b"\n")
        (output / "fixed-controls.json").write_bytes(encode(frozen(CONTROLS))+b"\n")
        phase = "wrong_binary"
        try:
            group.export(group.Fit(CONTROLS[0][1], CONTROLS[0][2], CONTROLS[0][3]),
                         **dict(options, provider_binary_sha256="0"*64))
        except subprocess.CalledProcessError as exc:
            require(b"MARS provider binary mismatch" in exc.stderr, "wrong refusal cause")
            refusals.append(dict(case=phase, origin="provider", native_prediction_calls=0))
        else:
            raise ValueError("wrong native binary was accepted")
        good = (output / calls[0]["directory"] / "request.bin").read_bytes()
        for phase, field, changed in (("wrong_revision", "provider_revision", "0"*40),
                                      ("publication_hold", "public_promotion_hold", False)):
            line, data = good.split(b"\n", 1)
            manifest = json.loads(line)
            manifest[field] = changed
            bad = encode(manifest)+b"\n"+data
            try:
                subprocess.run([str(options["provider_python"]), "-I", "-B", str(ROOT / "frontier/mars_prediction.py"),
                                "--worker", "--provider-root", str(options["provider_root"])],
                               input=bad, capture_output=True, check=True, timeout=120)
            except subprocess.CalledProcessError as exc:
                require(b"IPC" in exc.stderr, "wrong manifest refusal cause")
                refusals.append(dict(case=phase, origin="provider", native_prediction_calls=0))
            else:
                raise ValueError("changed manifest accepted")
        phase = "missing_provider"
        try:
            group.export(group.Fit(CONTROLS[0][1], CONTROLS[0][2], CONTROLS[0][3]),
                         **dict(options, provider_root=output / "absent-provider"))
        except ValueError as exc:
            require("provider" in str(exc), "wrong missing-provider refusal")
            refusals.append(dict(case=phase, origin="consumer", native_prediction_calls=0))
        else:
            raise ValueError("missing provider was accepted")

    errors, comparisons, decoded, refused_decoded = [], [], 0, 0
    expected_models = {name: (knots, coefficients) for name, knots, coefficients, _ in CONTROLS}
    expected_models["outer_holdouts"] = ((), (F(700), F(-1), F(3), F(2)))
    holds = dict(synthetic=True, public_promotion_hold=True, publication_authorised=False,
                 care_approval=False, empirical_admission=False, estimation="fixed_design_ols",
                 epistemic_class="modelled_scenario", track_11_causal_status="not_estimable",
                 track_11_economic_status="not_estimable", empirical_design_accepted=False,
                 economic_model_accepted=False, ecological_inference_caveat=True,
                 causal_effect=None, qaly_gain=None, icer=None, emails_sent=0, mars_pinned_revision=PIN)
    for call in calls:
        folder = output / call["directory"]
        if call["returncode"]:
            require(not (folder / "reply.bin").read_bytes(), "refusal returned an apparent prediction")
            require(b'"event":"native_prediction"' not in (folder / "stderr.log").read_bytes(),
                    "refusal executed a prediction")
            if call["case"] == "wrong_binary":
                _, value = decode((folder / "request.bin").read_bytes())
                require(value["provider"]["native_library_sha256"] == "0"*64, "wrong binary control lost")
                refused_decoded += 1
            continue
        manifest, value = decode((folder / "request.bin").read_bytes())
        response_manifest, result = decode((folder / "reply.bin").read_bytes(), value)
        decoded += 2
        require(value["provider"]["native_library_sha256"] == args.provider_binary_sha256, "wrong executed library")
        require(encode({k: value["metadata"][k] for k in holds}) == encode(holds), "scientific hold changed")
        require(value["row_ids"] == list(range(len(value["rows"]))) and result["row_ids"] == value["row_ids"],
                "input/output row order changed")
        knots, coefficients = expected_models[call["case"]]
        model = value["model"]
        require(encode(model["coefficients"]) == encode(list(map(float, coefficients)))
                and [t["knot_val"] for t in model["basis_terms"][4:]] == list(map(float, knots))
                and all(t["gcv_score"] is t["rss_score"] is None for t in model["basis_terms"]),
                "known-answer model or missing scores changed")
        expected = oracle(value["rows"], coefficients, knots)
        actual = result["predictions"]
        require(len(actual) == len(expected) and all(type(v) is float and math.isfinite(v) for v in actual),
                "invalid native prediction column")
        error = max(abs(F(v)-y) for v, y in zip(actual, expected, strict=True))
        require(error <= F(1, 10**9), "independent rational prediction comparison failed")
        errors.append(error)
        if call["case"] == "linear":
            require(result["metadata"]["protected_status"] == dict(
                status="suppressed_synthetic_marker", value=None, observed_zero=0)
                and result["metadata"]["scientific_limitations"] == ["invented values only", "no empirical identification"],
                "protected marker or scientific limitation lost")
        events = []
        for line in (folder / "stderr.log").read_text().splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict) and event.get("event") == "native_prediction":
                events.append(event)
        require(events == [dict(event="native_prediction", method="earth_model_spec_1_0_prediction",
                                rows=len(value["rows"]), model_sha256=digest(model),
                                native_library_sha256=args.provider_binary_sha256,
                                native_prediction_calls=1, compiled_fit_calls=0)], "missing actual call record")
        comparisons.append(dict(case=call["case"], directory=call["directory"], rows=len(actual),
                                request_sha256=sha256((folder / "request.bin").read_bytes()).hexdigest(),
                                reply_sha256=sha256((folder / "reply.bin").read_bytes()).hexdigest(),
                                exact_error=str(error), max_abs_error=float(error),
                                prediction_sha256=digest(actual), model_sha256=manifest["model_sha256"],
                                response_payload_sha256=response_manifest["payload_sha256"]))
    require(len(comparisons) == 28 and sum(c["case"] == "outer_holdouts" for c in comparisons) == 25
            and len(refusals) == 4 and len(calls) == 31, "incomplete selected-boundary qualification")
    require(source_identity() == before, "consumer changed during execution")
    return dict(schema_version="track20.mars.selected_prediction.v1", status="passed",
                scope="selected_grouped_portable_prediction_validation",
                consumer_revision=before["revision"], consumer_tree=before["tree"], tracked_source_clean=True,
                source_sha256=before["source_sha256"], provider_revision=PIN, provider_tree=TREE,
                native_library_sha256=args.provider_binary_sha256,
                consumer_python="3.15.1", pyarrow="27.0.0", polars="2.2.0", provider_python="3.14.10",
                native_prediction_calls=len(comparisons), compiled_fit_calls=0,
                independently_decoded_messages=decoded, independently_decoded_refusal_messages=refused_decoded,
                fixed_controls=3, application_export_checks=25,
                predictions=sum(c["rows"] for c in comparisons), comparisons=comparisons,
                fixed=fixed, refusals=refusals, max_abs_error=float(max(errors)),
                exact_application_unchanged=True, application_sha256=digest(frozen(baseline)),
                synthetic_only=True, public_promotion_hold=True, scientific_acceptance=False,
                publication_authorised=False, general_training_parity=False, full_stage_b_complete=False,
                production_implementations_retired=[])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--provider-python", type=Path, required=True)
    parser.add_argument("--provider-binary-sha256", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir = args.output_dir.resolve()
    require(args.output_dir != ROOT and ROOT not in args.output_dir.parents, "external evidence directory required")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    try:
        receipt = verify(args)
    except Exception as exc:
        receipt = dict(schema_version="track20.mars.selected_prediction.v1", status="failed",
                       scope="selected_grouped_portable_prediction_validation", exception=type(exc).__name__,
                       message=str(exc), provider_revision=PIN, provider_tree=TREE,
                       public_promotion_hold=True, scientific_acceptance=False, publication_authorised=False,
                       production_implementations_retired=[])
        (args.output_dir / "receipt.json").write_bytes(encode(receipt)+b"\n")
        raise
    else:
        (args.output_dir / "receipt.json").write_bytes(encode(receipt)+b"\n")
        print(json.dumps({k: receipt[k] for k in ("status", "native_prediction_calls",
              "independently_decoded_messages", "max_abs_error", "consumer_revision")}, sort_keys=True))
    finally:
        files = {str(p.relative_to(args.output_dir)): dict(bytes=p.stat().st_size,
                 sha256=sha256(p.read_bytes()).hexdigest())
                 for p in sorted(args.output_dir.rglob("*")) if p.is_file() and p.name != "artifact-index.json"}
        (args.output_dir / "artifact-index.json").write_bytes(encode(dict(schema_version=1, files=files))+b"\n")


if __name__ == "__main__":
    main()
