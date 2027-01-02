# Regional-first descriptive equity profiles

The offline supplement joins published healthcare rates to population
distributions
of deprivation at exact ASGS2021 SA3 support. It presents digital inclusion at
its
own published geography. It does not assign Queensland digital scores to FNQ or
infer a digital-health association from incompatible geography.

The accepted execution first covers six FNQ SA3s, then all 340 published SA3s.
The FNQ definition is Cairns - North, Cairns - South, Innisfail - Cassowary
Coast,
Port Douglas - Daintree, Tablelands (East) - Kuranda and Far North. These form a
statistical study region, not an official HHS or community boundary. The telecom
inventory's source-LGA selection is a separate regional context.

## Inputs and rights

The [source lock](../conductor/protocols/continuation-20261218-source-lock.json)
fixes exact bytes, attribution, reference period, native support, terms and
reuse
decisions for the ABS 2021 SA3 population-distribution workbook, ABS copyright
page and ADII 2025 report. ABS terms retain product exceptions. ADII text/data
and derived tables retain CC BY-NC-SA 4.0; logos are excluded. Public
availability
does not imply unrestricted reuse. Original source files and real derived tables
remain outside Git.

The [health supplement](health-descriptive.md) supplies the exact admitted
AIHW HPF76 and PHC19 observations. Each profile joins by geography type,
vintage,
code and reviewed original names. The three explicitly reviewed 32-character ABS
name truncations retain both names and a match classification. Other name
differences fail; no generic prefix or fuzzy matching is used.

## Provision and acquire

Use the repository's Python 3.15.1 environment. The original PDF extraction
also requires Poppler's `pdftotext`. Check the interpreter and install the
locked workbook reader before offline analysis.

```sh
.venv/bin/python -I -B --version
uv pip install --python .venv/bin/python --only-binary=:all: --require-hashes \
  -r requirements-description.txt
```

Explicit online preparation can reacquire the three exact ABS/ADII files:

```sh
.venv/bin/python -I -B tools/acquire_descriptive_sources.py \
  --source-lock conductor/protocols/continuation-20261218-source-lock.json \
  --output ../descriptive-sources
```

Choose a new destination outside the repository. Changed publisher bytes, unsafe
paths, unexpected hosts, size differences or hash mismatches refuse acquisition;
they require source review. The recorded acquisition actually reacquired all
three exact files. The AIHW input archives and terms are prepared separately as
described in the health guide, including the retained originals when a publisher
endpoint is unavailable. No alternate credentials or access-control bypass is
part of acquisition.

### Retain verified progress and recover existing originals

The same helper accepts an optional external cache. Its `source-lock.json`
contains the exact supplied lock bytes; `objects/<sha256>` contains
independently
copied, verified source bytes. Use one writer per cache. A changed lock requires
a different cache, even when only its JSON formatting differs.

```sh
.venv/bin/python -I -B tools/acquire_descriptive_sources.py \
  --source-lock conductor/protocols/continuation-20261218-source-lock.json \
  --cache ../descriptive-cache --output ../descriptive-sources
```

An interrupted packet leaves no successful output directory. Its already
verified
objects remain in the cache, alongside an immutable `attempts/*/receipt.json`
failure record. Each later invocation rechecks cached length and SHA-256 before
reuse; corrupt objects are refused and never replaced. The helper performs no
automatic retry. Investigate the recorded failure before deliberately retrying
an incomplete packet. The original mode without `--cache` still discards its
temporary files on failure.

For a complete cache, add `--cache-only` and select a fresh output directory.
A missing object fails without contacting a publisher. This retains the existing
ABS/ADII host list and ten-megabyte per-file acquisition limit.

Previously saved original archives and their terms can instead be copied from
a complete retained source root, using the same source-lock validator:

```sh
.venv/bin/python -I -B tools/acquire_descriptive_sources.py \
  --source-lock "$REVIEWED_SOURCE_LOCK" \
  --retained-root "$RETAINED_SOURCE_ROOT" \
  --output ../recovered-sources
```

`--retained-root` is an offline mode and cannot be combined with cache options.
It requires every locked original and terms file at its declared relative path,
checks their exact identities and research-use decisions, then checks the fresh
copy again. It does not apply network host or download-size limits because it
never requests a URL. Source, cache and output paths must be physical
directories
outside Git; inputs and outputs cannot overlap. The retained originals are not
modified. Existing output directories and symlinked inputs are refused.

Receipts distinguish publisher acquisition, cache reuse and retained recovery.
Source bytes remain deterministic; attempt times and receipt identities are
specific to each invocation. Recovery does not grant redistribution, register a
catalogue partition, run an analysis or supply scientific acceptance. Real
analytical execution and catalogue preparation remain in the reviewed GitHub
Actions workflow, with Track 15 retaining catalogue ownership.

## Execute FNQ before national

First run the health supplement for FNQ and nationally. Independently retain
each
successful receipt's SHA-256. The example paths below are outside the checkout;
the hash placeholders must be replaced by the reviewed receipt identities.

```sh
.venv/bin/python -I -B tools/regional_equity.py --offline \
  --source-lock conductor/protocols/continuation-20261218-source-lock.json \
  --source-root ../descriptive-sources --scope fnq \
  --health-receipt ../health-fnq/receipt.json \
  --expected-health-sha256 REVIEWED_FNQ_HEALTH_RECEIPT_SHA256 \
  --output ../equity-fnq

.venv/bin/python -I -B tools/regional_equity.py --offline \
  --source-lock conductor/protocols/continuation-20261218-source-lock.json \
  --source-root ../descriptive-sources --scope national \
  --health-receipt ../health-national/receipt.json \
  --expected-health-sha256 REVIEWED_NATIONAL_HEALTH_RECEIPT_SHA256 \
  --regional-receipt ../equity-fnq/receipt.json \
  --expected-regional-sha256 REVIEWED_FNQ_EQUITY_RECEIPT_SHA256 \
  --output ../equity-national
```

National execution checks a successful FNQ receipt, the separate trusted hash,
current producer/validator/health source identities, exact six-SA3 support and
all six output files with their hashes and byte counts. Existing output paths
are refused. The supplement performs no network calls. This is a Python tabular
qualification; it does not replace the native `dhe` manifest, sandbox or spatial
runtime qualification.

## Outputs and accepted result

Each immutable output directory contains `seifa_profiles.csv`,
`adii_geographic_context.csv`, `health_seifa_profiles.csv`,
`health_linkage_exclusions.csv`, `summary.json`, `report.md` and `receipt.json`.
The
[qualification](../conductor/verification/continuation-20261218/description/qualification.json)
binds the accepted code and executed regional/national receipts.

FNQ has 24 latest all-person health profiles, six areas and 286,008 usual
residents, including 1,713 without scored SA1 support. National execution has
1,360 profiles across 340 areas and no join exclusions. Forty-three health cells
remain missing with their source status; profile count is not a count of numeric
rates. Twelve rows retain the
three reviewed name differences, once for each of four health outcomes.

The national SA3 population sum is 25,369,716 against the separately published
25,422,629. The difference of 52,913 is unresolved and is not allocated to
areas.
The scored population agrees exactly at 25,249,743; the discrepancy is entirely
in the excluded/unscored totals, 119,973 across SA3s versus 172,886 nationally.
General source caveats do not establish the cause of this particular difference.

IRSD below 900 is a prespecified distribution summary over scored SA1
populations,
not a population quintile or an individual attribute. Health rates retain their
publisher denominators; Census populations never replace Medicare ERP. PPH
standardised rates are not averaged or reconstructed from counts. Suppression
and source status remain explicit.

ADII Figure 1 contributes 44 scores across Australia, eight states/territories,
capital cities and the rest of Australia. The 2025 report describes 2024
collection. Its revised affordability measure is not compared with earlier
releases. Figure 1 has no confidence intervals; differences computed from its
rounded displayed values may differ from unrounded publisher calculations.

The [separate dashboard extract](track-07-digital-inclusion.md) provides native
LGA estimates. Its map IDs lack a verified ABS vintage, so the SA3 profiles
remain unchanged.

## Which observations can be compared?

The [offline audit](../tools/equity_join_audit.py) checks four tables from the
[two public releases](track-07-digital-inclusion.md#public-data) against their
published file identities. Keep the snapshots outside Git and separate by
licence. Only the following files are read from those snapshots.

| Root | Relative paths for each of `fnq` and `national` |
| --- | --- |
| ABS | `seifa/<scope>/seifa_profiles.csv` |
| ADII | `<scope>/adii_lga.csv` |

The 19 December replay used the reviewed release reader that verifies SEIFA
entries against the regional and national source receipts. All four public
file digests and both support tables matched. The original
[join audit](../conductor/verification/continuation-20261218/description/join-audit.json)
and
[overlap receipt](../conductor/verification/continuation-20261218/description/health-irsd-overlap.json)
remain fixed for their existing consumers. Only the reader, implementation
and receipt references changed in the new editions.

Use physical directories without symlinks. The command checks FNQ before
Australia and compares the result with the
[retained audit](../conductor/verification/continuation-20261218/description/join-audit-20261219.json)
.

```sh
.venv/bin/python -I -B tools/equity_join_audit.py --offline \
  --abs ../abs-snapshot --adii ../adii-snapshot | \
  cmp - conductor/verification/continuation-20261218/description/join-audit-20261219.json
```

The
[profile replay](../conductor/verification/continuation-20261218/description/health-irsd-overlap-20261219.json)
reproduced the original observation and profile hashes. All 24 FNQ pairs had
both values. Nationally, all eight cells without an IRSD share fell among
the 43 missing health cells. Another 35 lacked health data alone. Both values
were available for **1,317 of 1,360** outcome and area pairs. Each area
contributes four outcomes. The earlier summary-only bounds remain in the
[join audit](../conductor/verification/continuation-20261218/description/join-audit-20261219.json)
.

Run the producer and an independent raw-cell reader against the same frozen
inputs. The AIHW copyright page captured for replay differs from earlier
snapshots. The underlying archives matched and no new rights are inferred.

```sh
.venv/bin/python -I -B tools/health_irsd_overlap.py --offline --abs "$ABS" \
  --aihw "$AIHW" | \
  cmp - conductor/verification/continuation-20261218/description/health-irsd-overlap-20261219.json
.venv/bin/python -I -B tests/verify_health_irsd_overlap.py --offline --abs \
  "$ABS" --aihw "$AIHW"
```

Nationally, 102 SA3 labels also appear verbatim among dashboard LGA labels.
The provider units have no confirmed ABS vintage or SA3 population support.
None qualifies as a geographic match. The dashboard's four disputed cells
remain blank. Keep its estimates and the report's aggregate scores in
separate panels. The audit estimates no digital association or effect.

## Causal and economic readiness

```sh
.venv/bin/python -I -B tools/source_readiness.py --offline \
  --source-lock conductor/protocols/continuation-20261218-source-lock.json \
  --source-root ../descriptive-sources \
  --study-protocol conductor/protocols/continuation-20261218-study-readiness.json
```

The current
[readiness execution](../conductor/verification/continuation-20261218/readiness/execution.json)
returns `not_estimable` for both studies and leaves effects, ICERs and QALYs
null.
Nine causal gates and eight economic gates record specific missing or
insufficient
evidence. Even a fully passed checklist returns eligibility for independent
scientific review, never an automatically identified effect. Unit-cost and
utility
sources have not yet been selected or admitted. These gates do not block
descriptive output.

See the [current findings and remaining work](continuation-20261218.md) for
interpretation, the full health results and the programme's outstanding
evidence.
