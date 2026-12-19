# Emergency corridor CLI and reproducibility

Track 03 adds a bounded crash import, native road-corridor analysis and an aggregate
report to the shared offline Rust runtime. The qualified runtime is Linux x86_64;
native engines and source bytes are pinned in each run. This is a descriptive
research workflow. It does not calculate emergency-call success, ambulance
dispatch or response times, clinical readiness, or all-modality access to care.

## Commands

Use the shared runtime configuration described in [foundation-runtime.md](foundation-runtime.md).
The job file contains exact local paths, SHA256 hashes, source/terms receipts,
dependency bundles and explicit parameters. Output directories must be new.

```sh
dhe contracts validate --fixture emergency-corridor-small
dhe --runtime runtime.local.json --offline corridor import-crashes --job \
  crash-job.json --output /absolute/new/crashes
dhe --runtime runtime.local.json --offline corridor analyse --job \
  analysis-job.json --output /absolute/new/analysis
dhe --runtime runtime.local.json --offline corridor report --job \
  report-job.json --output /absolute/new/report-run
dhe --runtime runtime.local.json --offline manifest verify --input /absolute/new/report-run/manifest.json
```

The corresponding generic job operations are `corridor-import`,
`corridor-analyse` and `corridor-report`. The common contract and manifest
validators replace the proposed track-specific validation aliases. Schema
validation alone does not verify source bytes; use `manifest verify` for the
complete local source, terms, runtime, dependency and output closure.

## Source admission

The first crash adapter accepts the qualified Queensland Transport and Main Roads
CKAN response for Cairns Region and 2025. It checks the complete selected response,
the publisher field dictionary, exact source identity and terms. Month-grain
support remains an interval: no incident day, timezone or positional accuracy is
invented. The local audit retains every original row and explicit missing-location
or other exclusion reason. Publisher-defined hospitalised casualties are people
sent to hospital, not verified admissions or a harmonised serious-injury measure.

Facility identity comes from the accepted Track 02 hospital receipt. A separate,
hash-bound reviewed capability document qualifies the selected public emergency
department statement. The synthetic capability branch is restricted to wholly
synthetic inputs. Source rights remain separate: the crash licence does not grant
rights in hospital documentation, road data or carrier maps.

## Frozen analysis and sensitivities

The required protocol asset lists scenario IDs and their complete settings. Each
analysis must exactly match one entry. This makes the executed method reviewable;
the software does not assert prospective preregistration or external scientific
validation merely because a protocol matches.

Select the admitted graph/profile, physical road parents, highway classes,
segmentation spacing, crash severity/window, matching tolerance, host/technology
coverage and exact facility versions explicitly. Directed aliases represent one
physical parent for length and crash counting. Native geodesic length and
projected matching use recorded coordinate operations. An ambiguous parent match
is excluded from exact burden rather than assigned arbitrarily. A matched event
belongs to one child segment, including at a split vertex.

Missing coverage is unknown. A host can be called negative only when all required
technologies have explicit compatible negative support over the segment. MVNO
brands do not create additional physical hosts; documented shared RAN groups do
not establish independent power or backhaul. Ground routes preserve finite,
unreachable and unknown states. Compatible traffic exposure is required before
any crash or casualty rate is reported.

The public protocol freezes six cases: the baseline, a 10 m matching tolerance,
500 m sampling, a first-half-year window, a separate native graph with positive
road speeds scaled to 80%, and omission of the admitted carrier map. The profile
sensitivity preserves stated turn and ferry-duration assumptions. It is not an
estimate of actual travel speed during an emergency.

## Outputs and sharing

Analysis produces canonical `corridor_risk`, `corridor_area_allocation` and
`route_time` tables, native audit artifacts, `bundle.json` and the shared manifest.
The complete canonical bundle remains local and can contain source geometry.

The portable `report/` directory contains `report.md`, `summary.json`,
`sensitivity.csv`, `source-licences.json` and `manifest.json`. It independently
recomputes counts and length summaries, binds each direct producing analysis and
its protocol, and reports any frozen scenarios omitted from the selection. It
excludes raw crash identities, crash coordinates, segment geometry and raw
engineering objects. Exact native area context is not population exposure to
traffic and is not allocated to individual crashes.

The report is for local review. It preserves attribution and conditional sharing
terms, including ODbL and the hospital-document no-derivatives condition; it does
not grant redistribution or publish automatically. Numeric CSV is subject to the
same source-rights boundary as the other report files.

## Qualification and failure handling

The contract, importer, analysis and report drivers under `tests/qualify_corridor*`
exercise the actual CLI and pinned native engines. Their receipts distinguish
synthetic known answers, bounded public execution, targeted review controls and
external scientific validation. The accepted code and executable hashes appear
in [the Track 03 receipts](../conductor/verification/track-03/).

Each original dependency is fully validated before report-specific projection.
The projection correction described below passes its final clean 19-check
native gate and complete six-producer report gate; the exact receipts are
retained with Track 03. Manifest verification
reuses that exact parsed bundle, and report projection reads only the tables it
needs after full admission. Exact typed foreign-key and graph/alias indexes avoid
repeated full-road scans. These changes preserve the original row equality,
membership, source, terms, artifact and canonical-output checks. Failed or
interrupted runs are retained as such; only complete published outputs and
successful verification receipts establish acceptance.

For `corridor-report`, every original native geometry is checked before unused
road rows are removed. Exact graph-qualified corridor parents, aliases and
declared road foreign keys are retained. Unqualified semantic relationships
retain the complete inventory. A temporary compact cache still checks
conflicting identities across every original road row, including omitted rows;
the same `Value` equality semantics are preserved. All other canonical tables
and exact producer comparisons remain unchanged, and final foreign-key/semantic
validation still applies.

The report run and portable provenance declare retained/omitted counts and
identify the parent canonical road table as selected support, not a complete
routing graph. Original producer bundles and content hashes remain
authoritative. The earlier six-producer run recorded SIGKILL (-9) and peak RSS
1,189,128 KiB; its signal cause is not independently established. The corrected
run returned zero in 86.90 seconds with peak RSS 958,508 KiB, and its complete
manifest verification passed. Preserve both the failure receipt and successful
qualification rather than relabelling the earlier run.

## Restoring archived evidence for replay

Some large producer and source directories are retained in verified evidence
packs rather than left unpacked in scratch storage. Historical receipt paths
remain unchanged. Restore the exact archived layout and verify its indexed
hashes before replay or full manifest verification; an unavailable local path
is not permission to replace the source with a newer download. The repository
holds contracts, code and bounded receipts, not every empirical source byte or
the full native runtime. Root records the actual evidence-pack and delivery
locators in the completion material.
