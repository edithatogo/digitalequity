# Exact Populate allocation receiving

Populate [PR 24](https://github.com/edithatogo/populate/pull/24) was received
upstream at `e79a947f7574182fce52cc702e6162c0dcd5cd16`, with reviewed tree
`37bf05b4a5337655e7bf65ca360e83bd1552561b` and Cargo lock SHA256
`7e948b84dfca6aecf88c45931e911300fe08f965e54eac437dcda3881b2b749d`.
Three independent review roles and all 15 hosted checks passed.
The original offline cache failure remains separate historical evidence.

## Two precision contracts

The new `largest_remainder_exact_rational_v1` policy accepts canonical
numerator/denominator strings, requires their exact sum to equal an explicit
unsigned 64-bit total, and allocates by descending exact remainder. Equal
remainders retain ascending input order. Its native JSON entry point is
`integerize_largest_remainder_exact_json`.

For weights `1/2 - 10^-18` and `1/2 + 10^-18`, exact allocation is `[0, 1]`.
The retained binary64 API sees two `0.5` values and returns `[1, 0]` under
its established tie rule. These inputs have different represented precision.
No output tolerance reconciles the integer answers. Seeded TRS remains a
separate policy. Exact allocation does not recover precision lost in fitting.

## Typed receiving boundary

`frontier/populate_exchange.py` calls the existing native entry point through
the shared `provider_ipc` transport. Both manifests identify the exact merged
provider, method, policy, lock, count units, numerical representations,
missingness rule, protected status, publication hold and linked digests.
The caller supplies a qualified native module. This exchange performs no
installation or implicit provider selection.

Weights remain exact decimal integer strings. Target and result counts also
use decimal strings on IPC so the full `u64` range survives the shared
transport's signed integer column. The application receives checked integer
counts. Missing weights are refused. Protected status is preserved and every
comparison stays on publication hold.

The receiving driver independently decodes both Arrow streams with Polars.
It compares the five historical allocations, reversed and unreversed near
ties, exact ties, zero and maximum counts, the denominator boundary, and
256 generated controls, with and without protected status. Native refusal
and transport tests reject malformed or missing input, changed manifests,
precision, units, holds, shapes and non-conserving responses.

After provisioning the exact provider and locked consumer environment:

```bash
python -I -B tests/test_track20_exact_allocation.py
python -I -B tests/verify_track20_exact_allocation.py \
  --provider-root /absolute/path/to/merged/populate \
  --library /absolute/path/to/merged/populate/target/debug/lib_populate_native.so
```

The receipt records actual source, library, control and transcript identities.
Runtime inventories and ephemeral synthetic rows remain outside Git. Passing
software comparisons grant neither scientific admission nor publication.

## Stage A and rollback

Upstream receiving and the bounded consumer Stage A were completed through
[Digital Equity PR 341](https://github.com/edithatogo/digitalequity/pull/341)
at `9832498c4a1b7f4b6bca73b4e23f486be29e34b5`. The initial receiving slice
left production allocation, the cohort/TRS pin and historical receipts
unchanged. This acceptance concerns exact allocation, not general native
IPF fitting or a replacement of the TRS policy.

Rollback the additive exchange, schema, driver, test registration and
workflow step together. Preserve upstream and failed-attempt records.
No production implementation was removed by that receiving slice.

## Explicit bounded application selection

The application candidate adds an optional native allocation route to the
existing `run_twin_pipeline`, `generate_fnq_population`, `ipf_synthesize`
and offline twin CLI. The default local route remains available and its
historical replay stays unchanged. Adding this selection does not establish
full Stage B completion, production deployment or mirror retirement.

Provision the exact merged source and native library with the existing
Python 3.15.1 / Rust 1.101.0 locked build recipe. Retain the build command,
Cargo output and library, and obtain the passing exact-allocation receipt
from that build. The application loader requires the receipt's independently
pinned SHA256, source revision/tree, clean source and Cargo lock, matching
library bytes and the qualified Python/PyArrow/Polars versions. A JSON file
created by a caller is not a build attestation; the receipt must come from
the reviewed provisioning and qualification process. The loader performs
no download, installation or compilation.

The existing CLI selects the route only when all four native arguments
are supplied:

```bash
.venv/bin/python -I -B frontier/kairos_populate_fnq_twin.py \
  --offline --output /outside/git/native-twin.json \
  --populate-provider-root /outside/git/populate \
  --populate-library /outside/git/populate/target/debug/lib_populate_native.so \
  --populate-qualification /outside/git/exact-qualification.json \
  --populate-qualification-sha256 "$POPULATE_QUALIFICATION_SHA256"
```

Use `--protected` when the caller supplies an explicit protected marker.
An ILOC/IARE seed also sets the protected marker at the exact allocator
boundary. Missing or inconsistent arguments, changed identities, unsupported
inputs and provider failures refuse the selected route before writing a
twin output. There is no automatic local fallback. Library callers can use
`populate_exchange.load_native(...)` and pass its result as
`allocation_engine` to the existing application functions.

The local IPF fit stays exact. Its final fractions go directly to the native
integeriser as canonical numerator/denominator strings. Decimal inputs use
their exact public digit/exponent tuple; bounded nine-digit integer chunks
format the native components. Neither operation changes Python's global
integer-string limit or rounds through a Decimal context. The six-decimal
display remainder never becomes an allocation
input. Native application calls accept positive targets up to `2**64 - 1`
and at most 33,332 seed rows per call. The request uses `3 + 3n` typed rows
under the 100,000-row manifest ceiling. Each illustrative area in the
existing generator makes a separate 48-row call; there is no additional
aggregate area limit. The wider local target/row domain remains a distinct
available contract.

The native population records the actual allocator source, version, method, policy,
library and receipt identities separately from the local IPF fitter's
source hash. The received provider's [workspace version is 0.2.0](https://github.com/edithatogo/populate/blob/e79a947f7574182fce52cc702e6162c0dcd5cd16/Cargo.toml);
the native twin reports that version while retaining the old 0.1.0 local
fitting reference separately. Per-area request/reply manifests bind the output counts.
The frame, household rows, twin, resource rows and strategy rows retain
protected status, `public_promotion_hold=true`,
`publication_authorised=false` and `scientific_acceptance=false`.
The original CARE condition remains separately recorded; even a supplied
CARE receipt cannot release the allocator's independent hold.

Both existing area-export adapters consequently refuse these held native
twins. This candidate does not alter Dapane/Voiage staging permissions or
claim an empirical result. Full fitting replacement, the separate TRS
contract and any wider production retirement remain unqualified here.

## Application qualification and withdrawal

After building the pinned library, the extended existing driver exercises
the real application API and real CLI, records exact library bytes and
retains new evidence in a fresh directory outside Git:

```bash
.venv/bin/python -I -B tests/test_track20_exact_allocation.py
.venv/bin/python -I -B tests/verify_track20_exact_allocation.py \
  --provider-root /outside/git/populate \
  --library /outside/git/populate/target/debug/lib_populate_native.so \
  --application-output /outside/git/new-application-evidence
```

The additional replay checks closed-form fitted weights, five population
totals in both protected states, repeatability, exact near ties and stable
ties, large exact components under the unchanged default conversion limit,
both the default and explicitly selected Python Decimal implementations, derived
cascade quantities, all hold fields and area-export refusals. It makes the
local integerisation branch raise if the selected native pipeline reaches
it. Polars independently decodes the captured API exchanges. The real CLI
is compared with the API and refuses changed receipt identity and an
unsupported total without creating an output. Retained packet files,
bundles, commands, failures and an artifact index support independent
inspection. Unit tests with controlled engine doubles establish routing
and refusals only; they do not establish native execution.

The nested application receipt declares `native_route_added=true`,
`default_route_changed=false`, no retired implementations and
`stage_b_received=false`. The saved `native-qualification.json` retains the
earlier exchange-only scope, including its unchanged-production flag. The
combined stdout receipt explicitly records the added application selection.
Hosted execution, independent review and protected receiving are required
before calling the application candidate qualified and received.

To withdraw the selected route, use the unchanged local invocation without
native arguments. A code rollback removes the loader and selection,
provenance/hold plumbing and their registrations together, preserving the
received exact exchange, native APIs, historical controls and failure
receipts. This is an available rollback route, not a claim of an executed
production rollback or default-policy migration.

## Decimal backend portability correction

The [first hosted application attempt](https://github.com/edithatogo/digitalequity/actions/runs/52870339552/job/163673923279)
retained its native build and exact-allocation comparisons, then failed
while constructing the large Decimal control under the Python implementation.
That implementation converted the entire coefficient through `int(str)` and
hit the 4,300-digit guard. Its comparison with integer zero,
`as_integer_ratio()` used by `Fraction(Decimal)`, and `Decimal(large_int)`
serialization also depend on guarded whole-number conversions. The original
failure and source-forward V1 remain historical evidence; they do not qualify
the complete application route.

The correction constructs the control from digit tuples, validates sign and
zero using Decimal predicates, forms the exact fraction from its public tuple,
and formats only bounded integer chunks. Tests explicitly select `_pydecimal`
even when the accelerated implementation is available, retain the 4,300-digit
guard throughout, and refuse coefficients or fitted denominators beyond the
existing qualified bounds. The native qualifier also preserves the frozen
267-control digest and no longer changes the process-wide conversion limit.

`decimal_runtime` records the actual default implementation, the Python
implementation's source digest and the conversion limit. Each
`decimal_backend_checks` entry identifies its selection and implementation
using class identity against `_pydecimal.Decimal`; the shared `__module__`
name alone cannot distinguish them. A host without the accelerator reports
two Python configurations honestly. Local controlled-engine tests remain
separate from actual native execution and protected receiving.
