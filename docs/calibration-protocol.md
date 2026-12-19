# Track 13 empirical evidence protocol

Draft `0.1.0-draft` covers one prospective public study and one observation
family per locked packet. It prepares
[Track 13 PR-1](../conductor/tracks/track_13_empirical_calibration_20261218/plan.md)
for review. No observations were acquired. The
[Track 05 empirical limits](indoor-validation-report.md#scientific-limits-and-future-empirical-validation)
still apply.

## Offline use

From the repository root with the qualified local interpreter, run the first
command for the missing-evidence state or the second for a frozen packet. The
final command exercises fictional, temporary inputs.

```sh
.venv/bin/python -I -B tools/calibration_protocol.py --offline
.venv/bin/python -I -B tools/calibration_protocol.py --offline \
    --source-root "$SOURCE_ROOT" --source-lock "$LOCK" --expected-sha256 \
      "$TRUSTED_SHA256" \
    --expected-plan-sha256 "$PRECOLLECTION_PLAN_SHA256"
.venv/bin/python -I -B tests/test_calibration_protocol.py
```

Keep source bytes and outputs outside Git. Obtain the expected lock digest from
the retained admission record independently of the candidate files. Do not
regenerate it to clear a failed check. The command reads local files only and
writes one JSON summary to standard output. See the
[test packet builder](../tests/test_calibration_protocol.py) for the complete
input shapes and known answers.

A packet assembled after collection can contain a revised split. Supply the
optional `--expected-plan-sha256` from a separate pre-collection record to
compare the exact plan bytes with that earlier decision. A mismatch rejects the
packet even if its replacement lock and governance record agree. Without that
earlier digest the checker reports `prior_plan_digest_matched=false`. A match
cannot establish when the earlier record was created. The checker parses each
JSON object from the exact bytes it hashed.

## Source and governance checks

Use the [source readiness](../tools/source_readiness.py) lock version `1.0.0`.
Supply four distinct byte-locked sources with IDs `terms`, `plan`, `data` and
`governance`. Each requires a relative path, byte length, SHA-256, URL,
attribution, reference period, native support and rights including licence,
permitted local research use, redistribution decision and `terms_source_id` of
`terms`. Archive the applicable terms at that ID. Use separate packets for
different permission regimes.

The three structured sources are JSON objects. Extra or missing fields fail the
check. Use opaque study-scoped tokens for identities and categories, with an
alphanumeric first character and at most 96 ASCII letters, digits, dots,
hyphens or underscores. The values `unknown`, `missing`, `null` and
`suppressed` are reserved. Never supply directly identifying device, person or
address information. Code review of the input vocabulary remains necessary
because syntax cannot identify sensitive values.

- The governance record binds `study`, `family`, `plan_sha256`, `data_sha256`
  and `terms_sha256`. Require `access=public`, `decision=local_research`, a
  `review_ref` and `consent_basis` of `consented` or `documented_waiver`. The
  reviewer must verify the underlying decision, coverage of every included
  observation and current withdrawal status. Revoke affected packets on
  withdrawal.
- The plan declares `schema_version`, `study`, `family` (mobile or travel),
  `geography_type`, `geography_vintage`, `training_blocks`, `holdout_blocks`,
  `frozen_at`, `training_start`, `holdout_start` and `holdout_end`. Mobile
  plans also specify a positive integer `max_pair_seconds` chosen before
  collection. The test value of 120 seconds is illustrative.
- Data names the same `study` and `family`, sets `kind` to `synthetic` or
  `observed`, and supplies `rows`. Each row has a unique `id`, native `block`,
  repeated-sampling `cluster`, `instrument_token`, `instrument_class` and
  `method`. Times use whole UTC seconds in `YYYY-MM-DDTHH:MM:SSZ`.

The validator checks declarations and hashes. It cannot authenticate consent,
determine the actual date of freezing or confer permission to acquire,
redistribute or publish a release.

## Mobile measurements

One unit is a `pair` with exactly one `indoor` and one `outdoor` position.
Record `position` at collection. Verify the site and building context
independently of predicted coverage. Require the same `site`, block, cluster,
instrument and class, retail `operator`, underlying carrier `host`, radio
`technology` and probe `endpoint`. Distinct `at` timestamps must differ by at
most the specified tolerance. Document order, device configuration, access
conditions, failed attempts and repeat visits in the source record. Preserve
source-level exclusions and denominators separately.

Use `method=direct_upload_and_round_trip`. Record a finite nonnegative
`upload_mbps` in decimal megabits per second and a same-episode round-trip
probe. Require the unrounded ratio `8 * upload_bytes / upload_duration_us` from
nonnegative payload bytes and positive elapsed microseconds, both integers.
Record each whole-second measurement window with start `at` and positive
integer length `episode_seconds`. Both transfer and probe durations must fit
inside it. One instrument cannot occupy overlapping windows. Zero means a
measured zero. Missing or censored tests cannot be encoded as zero. Record
integral probe offsets on one monotonic clock whose zero is the start of this
episode (`at`). Require
`0 <= probe_start_us < probe_end_us <= episode_seconds * 1_000_000` and
`rtt_us = probe_end_us - probe_start_us`. A probe may finish exactly at the
episode boundary. Verify endpoint, clock units and direct probe semantics
against original instrumentation before admission. Arithmetic consistency alone
cannot establish those facts.

Assess indoor and outdoor upload and round trip jointly within each episode.
Separate marginal samples, tile means, signal proxies and one-way delays cannot
supply the joint outcome. Neither footprint geometry nor paired throughput
measures building materials or radio entry loss. Population prevalence and
clinical suitability remain unestimated.

## Reference travel

Use `method=observed_trip`. Record directed origin-destination `route`, travel
`mode`, operating `conditions`, `depart`, `arrive` and positive integral
`observed_seconds` equal to arrival minus departure. Overlapping trips from one
instrument fail. Align the endpoints, direction, timing convention, network
vintage, service destination and delay treatment with the model comparison
before fitting. A routed estimate cannot serve as its own reference. Preserve
cancelled, interrupted and unreachable journeys separately in the study
denominator.

## Holdouts and stopping rules

Freeze the block allocation by training start. Training runs from training
start until holdout start. Validation runs from holdout start until holdout
end. Both windows include the start and exclude the end. Require disjoint,
nonempty block lists. Both members of a pair and both ends of a journey must
fall inside the assigned window. Prohibit repeated instrument-time episodes.
Block, cluster, instrument and site or route identities are checked
case-insensitively across partitions. Resolve aliases, adjacent sites and
shared corridors into common clusters before assigning blocks. Undetected
aliases or geographic overlap invalidate independence. Repeated units within a
partition do not imply independent samples.

Repeated visits must preserve the instrument class for each instrument token.
Each site or directed route has one frozen block and repeated-sampling cluster,
including across visits that use different instruments. Resolve conflicting
assignments against the source before using the packet. Keep the original route
identity when a journey crosses a block boundary.

For synthetic packets, `units` counts pairs or trips and `support` separately
counts allocated and observed blocks, distinct clusters, instruments and sites
or routes in each partition. Partial block coverage stays visible. Distinct
labels cannot establish sample independence. Observed packets expose neither
counts nor identifiers. The outputs `heldout_accuracy` and
`baseline_comparison` remain null regardless of the split and prior digest
check.

The command refuses malformed or ineligible packets with exit 2 and no summary.
With exit 0 it reports `missing` without a packet, `incomplete` if either
partition lacks units, `synthetic_checked` for complete fixtures and
`requires_review` for complete observed packets. Only synthetic summaries
expose counts. All states keep `fit_authorised=false`,
`assessment_status=scenario_only` and both score and validated travel fields
null.

Before PR-2, independently review eligibility, exclusions and the frozen split.
Specify sampling strata including remoteness, network or mode, time and site
class, minimum independent support, baseline, residual metrics, cluster-aware
uncertainty and pass criteria before examining holdouts. Fit on training data
alone. PR-3 must retain holdout residuals by stratum, uncertainty, coverage and
unresolved failures. Reusing validation results for tuning requires a new
independent holdout. No empirical acceptance follows from this software check.

## Public source checks on 19 December 2026

The [Cairns survey checks](../conductor/verification/track-13-20261219/cairns-surveys.json)
cover two Queensland Department of Transport and Main Roads releases.
The [2014 diary](https://www.data.qld.gov.au/dataset/2014-cairns-region-household-travel-survey)
uses [CC BY 3.0 Australia](https://creativecommons.org/licenses/by/3.0/au/).
The [2022–23 diary](https://www.data.qld.gov.au/dataset/queensland-household-travel-survey-series/resource/ce9952b1-6eb2-46c1-94a5-dda2d144ebbe)
uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The years of collection and geography differ. The 2014 edition was
reweighted to 2014 and later gained 2016 SA1 codes. The newer edition uses
2021 SA1 codes. It weights complete households at LGA level and directs
users to person weights for stops and trips. Do not infer the correct
weight from a column name. No weights or individual records are used here.

Set FIRST and SECOND to the two retained ACCDB files in that order. The
command uses MDB Tools 1.0.1 on Linux x86_64. It checks schema and table
sizes on private copies of the verified bytes. Neither the row totals nor
the number of geographic codes measure independent support.

```sh
.venv/bin/python -I -B tools/cairns_travel_sources.py --offline \
  --survey-2014 "$FIRST" --survey-2022-23 "$SECOND"
```

A diary lacks verified paths, operating conditions, instrument timing
and a prospectively frozen split. The
[BITRE speed checks](../conductor/verification/track-13-20261219/bitre/README.md)
also describe aggregates. Hourly and monthly profiles reuse the same
roads and year. They cannot form independent training and validation sets.
Both evidence families retain scenario status and null validation scores.
