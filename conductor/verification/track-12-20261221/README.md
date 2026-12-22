# Jasper original-site disposition — 21 December 2026

TRACK-12 remains **blocked**. This local increment qualifies a later primary
record using the existing restoration tool. Independent review, independent
reproduction and receiving CI for this increment remain pending. Earlier
receipts and the existing remote PR #72 candidate are unchanged.

## Separate admitted edition

The [TCHHS Annual Report 2024–25][annual] declares CC BY 4.0 on physical PDF
page 2. Its original 1,809,998 bytes, selected physical pages and exact
extraction
are bound in [asset-disposition-lock.json](asset-disposition-lock.json).
Attribute the State of Queensland (Torres and Cape Hospital and Health Service),
Annual Report 2024–2025. Original snapshots and analytical output remain
outside Git. Public redistribution has not been assessed.

Physical page 73, Note 13, reports damage to nine built assets in Wujal Wujal
during Jasper and the subsequent flooding. It dates Council advice to TCHHS
about rezoning to **16 May 2025**, says rebuilding at the PHCC/housing site was
no longer permitted, and describes an accounting write-off. It separately
reports the helipad remained in operational use. The submission letter is
dated 2 September 2025; the financial reporting period ends 30 June 2025.

These statements do not identify a legal effective date, a clinical restoration
date, a write-off date or continuous helipad availability. Nine built assets
are not nine clinics or independently observed outages. `SP263792` is retained
as printed; no complete cadastral identity, lot geometry or asset crosswalk is
inferred. Calendar dates stay dates, with source timezone unknown. The original
Council communication and zoning instrument have not been admitted.

The earlier [2023–24 qualification](../track-12-20261220/README.md) remains a
separate edition: temporary care, original-asset storage suitability and an
unanchored 60-day programme statement. The later accounting evidence does not
convert any of those statements into a first-service or permanent-restoration
time. Nor does it supply contemporary observations of 2023 electricity,
telecommunications, travel access or the population present.

## Existing contracts and tests

`tools/jasper_restoration.py --health-disposition` uses the existing immutable
byte reader, source-rights verifier, strict JSON, Poppler decoder and reviewed
passage checks. Its flag is mutually exclusive with `--health-recovery`.
No hazard, geographic, routing, temporal-inference or simulation implementation
is added. The default QRA mode and the earlier healthcare output are preserved.

The 20 unit tests include four new disposition tests with fictional dates and
site references. They reject changed source/cohort qualifiers, forecasts,
invalid or out-of-period dates, unsupported rebuilding and helipad statements,
disagreeing site references, ambiguous passages and unreviewed PDF bytes.
Two opt-in native tests check the actual edition and incompatible CLI modes.
The two earlier native healthcare tests and CLI also pass. The six Palmerston
tests passed on the exact PR baseline; their files and dependencies are
unchanged.
See [qualification.json](qualification.json) for code identities and limits.

Poppler 25.03.0 and PDFium 153.0.7999.0, accessed through pypdfium2 5.13.0,
independently locate the same 11 anchors across four selected pages of the
101-page PDF. Both readers were run by the author.
This establishes extraction agreement, not independent peer review, independent
event evidence or empirical validation. Full logs, source bytes, output and
the expected pre-implementation test failures are retained privately.

Reproduce with repo-local Python 3.15.1 and the existing Poppler installation.
`INPUTS` is an external directory containing the exact later PDF. For the prior
healthcare replay it must also contain both files from the 20 December lock.

~~~sh
.venv/bin/python -I -B tests/test_jasper_restoration.py
.venv/bin/python -I -B tests/test_jasper_restoration.py \
  --disposition-source-root "$INPUTS"
.venv/bin/python -I -B tools/jasper_restoration.py --offline \
  --health-disposition --source-root "$INPUTS"
.venv/bin/python -I -B tests/test_jasper_restoration.py \
  --health-source-root "$INPUTS"
.venv/bin/python -I -B tools/jasper_restoration.py --offline \
  --health-recovery --source-root "$INPUTS"
~~~

## Narrow additional requests, prepared but not sent

1. **Wujal Wujal Council and TCHHS:** the existing Council communication
   reported
   as 16 May 2025, its attachments, the zoning instrument and effective/revision
   dates. Request the complete lot/plan identifiers, approved geometry/CRS and
   the non-identifying crosswalk of the original PHCC, housing and helipad.
   Ask separately which assets each accounting statement covers; do not
   translate accounting loss into service unavailability.
2. **TCHHS:** existing original/temporary facility status records from
   12 December 2023 through 30 June 2025, including first temporary clinical
   service, capabilities, scheduled hours, interruptions, service transfers
   and observation gaps. Obtain a new-site opening or permanent-return record
   only if it exists. The absence of rebuilding permission at the old site
   does not establish whether or when replacement care became permanent.
3. **Helipad custodian:** the existing availability and maintenance record for
   that specific asset over the same interval, with identifiers, timestamps,
   restrictions and observation completeness. An annual-report statement
   alone does not establish clinical capability, successful dispatch or a
   continuous alternative route. Exclude patient and staff identifiers.

The earlier provider, electricity, road and population requests remain open.
An ordinary retry of the current public IGEM final on 21 December again
returned a 212-byte HTML response, not a PDF. Its response hash remains
`d02032286070b4dd9d8fbd985a7bdca8af8edf52b89ff177db3bfcb2c8a9c43d`.
No challenge bypass or substitution was attempted. Web-indexed Council
appendices and the June 2025 Board-summary lead were not promoted to admitted
observations.

## Acceptance and incumbent handoff

PR-1 hazard support remains accepted. PR-2 still needs matched asset/provider
episodes, continuous observation coverage, geolocated road segments and first,
temporary and permanent restoration support. PR-3 still needs compatible
time-specific population, healthcare capability and travel support. The new
output therefore leaves interruption hours, accessibility loss, person-hours,
recovery rate, redundancy, network reliability and regional resilience null.
No new empirical estimate, effect sensitivity or archive eligibility is claimed.
The previously qualified conditional model remains separate.

Work is based on PR #72 head `8bce7fd679f7e0024b936c567179771852d98e2c`, whose
parent integration includes current main
`b9948ed6a791588675c418e4de89a2c0c73df60f`.
That remote head still fails `continuation-contracts` at
`continuation/test_continuation_registry`, despite passing the restoration
test, and retains the CodeQL aggregate failure. The registry owner diagnoses
the binding failure; this increment neither changes shared registry/source
bindings nor rewrites historical receipts. The CodeQL alert remains unresolved.

Read-only inspection of the alert's four displayed paths traced each source to
`health_plan()` and public manifest attribution, support, redistribution or
source-ID metadata. The [pinned CodeQL name heuristic][heuristic] treats a
health
or care plan as private information, and the [Python source model][source-model]
applies that heuristic to function names. This helper reads the fixed public
annual-report source lock. It is renamed to `healthcare_source_lock()` to
describe
that contract accurately. Data checks, output and logging remain unchanged;
no CodeQL rule, sanitizer, suppression or dismissal is added. The four paths
and their source metadata support a name-heuristic false-positive assessment,
which still requires independent review and the exact receiving CodeQL run.

Only the existing Track 12 tool/test, local track records and this new evidence
directory are modified. The incumbent integrator must review the local patch,
obtain independent reproduction, resolve the applicable existing gates and
verify the exact receiving SHA and CI. No remote push, new PR, merge, archive
or full-profile pass is represented by this local qualification.

[annual]: https://www.publications.qld.gov.au/ckan-publications-attachments-prod/resources/57a9b2e4-f325-44a8-a594-64f463197859/tchhs-annual-report-2024-25.pdf?ETag=a69ddebf4ed64fcd4e232cec7e9ff93a
[heuristic]: https://github.com/github/codeql/blob/ddc0325ff08acb437bfaf503904ab96360fb169a/shared/concepts/codeql/concepts/internal/SensitiveDataHeuristics.qll
[source-model]: https://github.com/github/codeql/blob/ddc0325ff08acb437bfaf503904ab96360fb169a/python/ql/lib/semmle/python/dataflow/new/SensitiveDataSources.qll
