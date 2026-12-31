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

Upstream receiving is complete for this allocation policy. Consumer native
execution, registered source bindings, independent review and protected
receiving must complete Stage A before a Stage B production change.
Current production allocation, the old cohort/TRS pin and all historical
receipts remain unchanged.

Rollback the additive exchange, schema, driver, test registration and
workflow step together. Preserve upstream and failed-attempt records.
No production implementation is removed by this candidate.
