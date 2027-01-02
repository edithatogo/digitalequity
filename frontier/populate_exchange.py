# SPDX-License-Identifier: Apache-2.0
"""Exact allocation through the existing native API and lossless typed IPC."""
from functools import lru_cache, partial
from hashlib import sha256
import importlib.util
from importlib.machinery import ExtensionFileLoader
import json
from pathlib import Path
import re
import subprocess
import sys

from frontier import provider_ipc as ipc

REVISION = "e79a947f7574182fce52cc702e6162c0dcd5cd16"
TREE = "37bf05b4a5337655e7bf65ca360e83bd1552561b"
PROVIDER_VERSION = "0.2.0"
LOCK_SHA256 = "7e948b84dfca6aecf88c45931e911300fe08f965e54eac437dcda3881b2b749d"
POLICY = "largest_remainder_exact_rational_v1"
METHOD = "integerize_largest_remainder_exact_json"
VERSION = "dhe.populate.exact-allocation.v1"
SCHEMA = Path(__file__).with_name("populate-exchange.schema.json")
MAX_WEIGHTS = 33332  # A request contains 3 + 3*n typed rows, at most 100000.
HOLDS = dict(public_promotion_hold=True, publication_authorised=False,
             scientific_acceptance=False)


def exact_integer_decimal(value):
    """Format a qualified unsigned component without a whole-number conversion.

    Nine-digit chunks obey even Python's smallest configurable decimal guard.
    The qualified numerator limit also bounds work and output length here;
    callers separately enforce the stricter denominator limit.
    """
    if type(value) is not int or value < 0 or value.bit_length() > 16448:
        raise ValueError("outside the qualified exact component domain")
    if value == 0:
        return "0"
    chunks = []
    while value:
        value, remainder = divmod(value, 10**9)
        chunks.append(remainder)
    return str(chunks[-1]) + "".join(f"{part:09d}" for part in reversed(chunks[:-1]))


def validate_runtime_identity(identity):
    """Validate recorded identity, without treating a declaration as provenance."""
    expected = dict(provider="populate", provider_revision=REVISION, provider_tree=TREE,
                    provider_version=PROVIDER_VERSION,
                    lock_sha256=LOCK_SHA256, method=METHOD, allocation_policy=POLICY,
                    python="3.15.1", pyarrow="27.0.0", polars="2.2.0")
    digests = {"native_library_sha256", "qualification_sha256"}
    if (type(identity) is not dict or identity.keys() != expected.keys() | digests
            or any(identity.get(k) != v for k, v in expected.items())
            or any(type(identity.get(k)) is not str
                   or re.fullmatch(r"[0-9a-f]{64}", identity[k]) is None for k in digests)):
        raise ValueError("invalid qualified Populate runtime identity")


def load_native(provider_root, library, qualification, qualification_sha256):
    """Load only the library bound by an explicitly pinned qualification receipt.

    The caller obtains the receipt from the reviewed source build and native
    qualification process. A caller-created JSON declaration is not an attestation.
    This offline loader checks those exact bytes; it does not install or compile.
    """
    receipt_path = Path(qualification).resolve(strict=True)
    raw = receipt_path.read_bytes()
    if sha256(raw).hexdigest() != qualification_sha256:
        raise ValueError("changed Populate qualification receipt")
    receipt = json.loads(raw)
    expected = dict(schema_version=1, status="passed", synthetic_only=True, method=POLICY,
                    provider_revision=REVISION, provider_tree=TREE,
                    provider_lock_sha256=LOCK_SHA256, python="3.15.1",
                    pyarrow="27.0.0", polars="2.2.0", cases=267, native_calls=534,
                    independently_decoded_messages=1068, native_refusals=6,
                    historical_cells=240,
                    historical_sha256="456c50a0c11b427c503157611f560e57e8d81f612745ff7cb8a9aadfdf2cb8c9",
                    exact_near_tie=[0, 1], binary64_near_tie=[1, 0], **HOLDS)
    if (type(receipt) is not dict
            or any(type(receipt.get(k)) is not type(v) or receipt.get(k) != v
                   for k, v in expected.items())):
        raise ValueError("invalid Populate qualification receipt")
    identity = dict(provider="populate", provider_revision=REVISION, provider_tree=TREE,
                    provider_version=PROVIDER_VERSION,
                    lock_sha256=LOCK_SHA256, method=METHOD, allocation_policy=POLICY,
                    native_library_sha256=receipt.get("native_library_sha256"),
                    qualification_sha256=qualification_sha256,
                    python=receipt["python"], pyarrow=receipt["pyarrow"], polars=receipt["polars"])
    validate_runtime_identity(identity)
    import polars
    import pyarrow

    if (sys.version_info[:3] != (3, 15, 1) or pyarrow.__version__ != identity["pyarrow"]
            or polars.__version__ != identity["polars"]):
        raise ValueError("Populate consumer runtime differs from qualification")
    provider_root = Path(provider_root).resolve(strict=True)
    library = Path(library).resolve(strict=True)

    def git(*args):
        try:
            return subprocess.check_output(["git", "-C", str(provider_root), *args],
                                           text=True, timeout=30).strip()
        except subprocess.SubprocessError as error:
            raise ValueError("unverifiable Populate source identity") from error
    if (git("rev-parse", "HEAD") != REVISION or git("rev-parse", "HEAD^{tree}") != TREE
            or git("status", "--porcelain", "--untracked-files=all")
            or sha256((provider_root / "Cargo.lock").read_bytes()).hexdigest() != LOCK_SHA256
            or not library.is_relative_to(provider_root / "target")
            or sha256(library.read_bytes()).hexdigest() != identity["native_library_sha256"]):
        raise ValueError("changed qualified Populate source or native library")
    spec = importlib.util.spec_from_file_location("_populate_native", library)
    if spec is None or not isinstance(spec.loader, ExtensionFileLoader):
        raise ValueError("unloadable Populate native library")
    try:
        native = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(native)
    except ImportError as error:
        raise ValueError("unloadable Populate native library") from error
    native._dhe_exact_identity = identity
    native._dhe_exact_qualification = receipt_path
    runtime_identity(native)
    return native


def runtime_identity(engine):
    """Recheck loaded bytes and pinned receipt before an application allocation."""
    identity = getattr(engine, "_dhe_exact_identity", None)
    validate_runtime_identity(identity)
    if (getattr(engine, "EXACT_ALLOCATION_POLICY", None) != POLICY
            or not callable(getattr(engine, METHOD, None))
            or sha256(Path(engine.__file__).read_bytes()).hexdigest() != identity["native_library_sha256"]
            or sha256(engine._dhe_exact_qualification.read_bytes()).hexdigest() != identity["qualification_sha256"]):
        raise ValueError("changed qualified Populate native runtime")
    return dict(identity)


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def header(protected, method, identity, rows, stream, reply_to):
    if type(protected) is not bool or method != METHOD or not 2 <= rows <= 100_000:
        raise ValueError("invalid exact allocation message")
    return dict(
        schema_version=VERSION, format="arrow_ipc_stream", provider="populate",
        provider_revision=REVISION, lock_sha256=LOCK_SHA256, method=METHOD,
        allocation_policy=POLICY, units="count", weight_precision="exact_rational_decimal",
        count_precision="u64_decimal", missingness="refuse_missing_weights",
        medallion_layer="silver", epistemic_class="modelled_scenario",
        protected=protected, public_promotion_hold=True, publication_authorised=False,
        scientific_acceptance=False, direction="request" if reply_to is None else "reply",
        rows=rows, request_sha256=identity if reply_to is None else reply_to,
        payload_sha256=identity, ipc_sha256=sha256(stream).hexdigest(),
    )


def pack(payload, protected, request_sha256=None):
    return ipc.packet(METHOD, payload, request_sha256,
                      header=partial(header, protected), validator=validator())


def unpack(raw, protected, request_sha256=None):
    return ipc.unpack(METHOD, raw, request_sha256,
                      header=partial(header, protected), validator=validator())


def call(engine, weights, target_total, *, protected, transcript=None):
    """Return native u64 counts; preserve exact strings, input order and holds.

    The caller provides the qualified native module. No fitting, provider
    installation, governance release or production selection occurs here.
    Target and result counts use decimal strings on IPC because the shared
    scalar transport's integer column is signed 64-bit.
    """
    if (type(weights) is not list or type(target_total) is not int
            or not 0 <= target_total < 2**64 or type(protected) is not bool):
        raise ValueError("exact weights, u64 target and protected boolean required")
    if getattr(engine, "EXACT_ALLOCATION_POLICY", None) != POLICY:
        raise ValueError("unqualified allocation policy")
    request = dict(weights=weights, target_total=str(target_total))
    sent = pack(request, protected)
    incoming = unpack(sent, protected)
    raw = getattr(engine, METHOD)(ipc.encode(incoming["weights"]).decode(),
                                  int(incoming["target_total"]))
    counts = json.loads(raw)
    if (type(counts) is not list or len(counts) != len(weights)
            or any(type(n) is not int or not 0 <= n < 2**64 for n in counts)
            or sum(counts) != target_total):
        raise ValueError("native allocation violated count shape or conservation")
    identity = ipc.digest(request)
    returned = pack(dict(counts=list(map(str, counts))), protected, identity)
    result = unpack(returned, protected, identity)
    if result != dict(counts=list(map(str, counts))):
        raise ValueError("changed exact allocation response")
    if transcript is not None:
        transcript.append((sent, returned))
    return [int(n) for n in result["counts"]]
