# Medallion implementation qualification — 20 December 2026

TRACK-15-PR-6 is implemented and qualified for the existing native `dhe`
workflow. [PR #58](https://github.com/edithatogo/digitalequity/pull/58) carries
the code alongside the existing PR #52 integration work and reuses PR #60
for distribution and shared producer repairs. Receiving delivery remains
separate from the software and synthetic native results below.

## Executed evidence

| Evidence | Result and scope |
| --- | --- |
| [Hosted contracts run](https://github.com/edithatogo/digitalequity/actions/runs/50559027765) | 26 checks passed, including Rust formatting, 263 library tests, one publication test, Clippy, locked build, 13 Python contract suites, three established parity suites and the new medallion CLI check. |
| Bronze CLI | Seven cases and 19 CLI decisions passed on the hosted binary. Receipt preservation, deterministic replay, changed bytes, conflicting identity, held rights, no overwrite and required offline execution are exercised. |
| Estimator, continuation and automation | The existing three profiles passed all 72 checks under explicitly pinned CPython 3.15.1 after adding the forward harness binding. |
| [Native qualification](native-qualification.json) | The exact GitHub-built executable passed eight actual synthetic native cases, covering four Bronze sources, six producing runs and all 72 retained files unchanged. |
| [Build identity](native-build.json) | The hosted binary and clean source tree are pinned by the existing build receipt. |
| [Native evidence bindings](native-evidence.json) | Source, driver, binary, receipt and artifact identities are recorded without placing source datasets, Parquet outputs or local runtime inventories in Git. |
| [Harness extension](harness-extension.json) | The two changed harness files have a new qualification binding. Both historical receipts and every other old pin remain unchanged. |
| [Consolidated implementation record](implementation.json) | Records the qualification scopes, exact evidence digests and receiving boundary. |

The native path produces canonical area, population, individual-observation
and tile-observation tables, then a population-weighted connectivity screening
result and its portable local report. The independent fixture oracle has
affected/evaluable/unknown/total population masses of 100/400/100/500 and a
screening fraction of 0.25. This is an entirely synthetic software check.

Native verification checks complete registered ancestry, original source
rights and native quality metadata, table-level Silver/Gold assignment,
precise portable-report members, and deterministic catalogue replay. Missing
ancestors, changed source or inventory bytes and replacement of an existing
catalogue are refused. Both the local clean build and the exact hosted build
passed this chain; the hosted build is the primary retained receipt.

## Review and corrections

Independent source review identified two compatibility cases that were fixed:
assemblies can preserve analytical tables and therefore derive their run layer
from emitted tables; unused acquired source receipts can remain held metadata
while every actual native input still requires admission and exact identity.
Portable report members are bound to existing producer declarations rather
than assigning all supporting metadata to Gold. No project dependency was added.

The [initial native failure](native-initial-failure.json) is retained. Its
map-free individual-test metric required matched predicted-covered support,
so the existing engine correctly refused it. The driver was corrected to use
the repository's established positive tile-aggregate case and oracle; the
production gate was unchanged.

The first combined Python run failed on historical harness hashes after the
new CI check was registered. Its receipt remains failed in the forward record.
A later attempt correctly failed the Python pin after a floating local alias
resolved to 3.15.3. A fresh nested environment bound to the explicit installed
3.15.1 executable then passed all 72 checks. Both successful native receipts
record 3.15.1 and completed before that alias drift. An initial reduced-debug
local Rust build was killed without a compiler diagnostic; successful local
builds and the complete hosted contracts run provide the qualified build evidence.

## Receiving and remaining scope

The initial PR #58 maintenance and standards workflows failed before creating
jobs. Their callers were unchanged from PR #52. GitHub rejected failed-job
retries with “This workflow run cannot be retried”. The primary startup
annotation was unavailable through the working connector and browser routes;
no specific startup cause is established by this evidence. A merged producer
adoption is reviewed separately and must retain its own forward qualification.

The catalogue reuses existing source, canonical, runtime and report contracts.
Original paths and historical receipts remain intact. Python continuation
supplements are not registered as native runs by this interface. This does not
qualify OSRM, every analytical producer, another platform, empirical findings,
source redistribution, a natural maintenance schedule or controller activation.
The eleven pre-existing acceptance holds remain unchanged.

See the [operating guide](../../../docs/medallion.md) for inventory structure,
commands, storage boundaries and rollback.
