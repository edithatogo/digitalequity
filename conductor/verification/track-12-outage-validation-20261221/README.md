# Track 08 / Track 12 — reusable offline outage-validation supplement

**Disposition:** locally implemented and tested; independent review, canonical
runtime, full repository verification and receiving CI remain outstanding. Do
not archive or claim empirical acceptance. Existing work packages: TRACK-08-PR-3
(provider source qualification), TRACK-12-PR-2 (evidence linkage), TRACK-12-PR-3
(population/time sensitivity). The Track 15 owner retains shared inventory and
explicit verification-profile ownership.

## Composition and compatibility

`tools/outage_validation.py` consumes the *existing*
`vodafone_outage_qualification_v1` and `optus_outage_local_preview_v1` outputs.
The later NBN source-quality continuation below adds a narrow, explicitly held
review receipt. It is a downstream diagnostic, not an alternative provider
parser, acquisition engine, native disaster model, admission authority or
orchestrator. The original tools, contracts, plans and historical receipts are
unchanged. The Optus preview cannot become analytical evidence, even if the
displayed count equals the parsed count. For Vodafone, the existing
qualification flag, original resource digests/lengths/URLs, capture chronology,
stable capture status, separate rights, native service/provider labels, checked
UTC timestamps and duration consistency must agree. A separate externally
reviewed source reference is required; byte agreement alone is not a complete
register or a denominator. Other provider formats require their own reviewed
adapter, rather than generic column guessing. The NBN diagnostic below does not
extend analytical eligibility.

The input is an externally reviewed `outage_validation_v1` JSON plan, supplied
with a trusted SHA-256 recorded independently of that file. Its `source_lock`
uses the existing `verify_sources` contract, including exact original bytes,
source-specific local-use decisions and terms. The producer receipt is decoded
from the checked byte buffer using `read_edition`; all original resources in the
producer receipt must match the verified source lock by byte count, SHA-256 and
URL. A source admitted for research copying alone is not necessarily admitted
for analysis. Do not change any actual source's rights to make the diagnostic
run. Missing evidence remains missing.

## Reviewed plan fields

- `format`: `outage_validation_v1`; `source_lock`: existing schema 1.0.0;
  `provider_receipt_id`: the retained qualifier output in the lock;
  `record_review`: separate evidence reference or null.
- `scope`: exactly one provider and native service label, geography version and
  population concept. Do not pool carrier, technology or service populations.
- `windows`: ordered, unique IDs; the first is `primary`, subsequent windows lie
  within it. Each has explicit `start` and `end` timestamps. Observation/window
  clocks use whole-second ISO 8601 with a known offset, normalized to UTC;
  capture clocks retain their original fractional precision. Intervals are
  half-open.
- `units`: unique support IDs. `asset` is null or an object with exact `id`,
  `version`, `start`, `end`; `identity_evidence` is a separately reviewed
  reference. No nearest-neighbour, place-name or administrative award inference.
  Contradictory overlapping versions are refused. `population` has `status`
  (`observed`, `unknown`, `suppressed`, `not_applicable`, `not_licensed`),
  `count` (nonnegative integer only when observed), and for observed counts
  `start`, `end`, `evidence`. Stale counts, unknown counts and missing evidence
  are not zero.
- `partition`: null, or an independently reviewed complete disjoint roster
  (`unit_ids`, `total_population`, `start`, `end`, `evidence`). A total must be
  independently specified and reconcile with all known unit counts. Aggregates
  are withheld outside the reviewed validity interval or if any count or the
  total is missing; the software does not prove geographic disjointness from
  distinct identifiers. The reviewer must check the underlying partition. An
  observed zero is permitted only with evidence and valid support.
- `observations`: unique `id`, `provider`, `service`, `asset_id`,
  `asset_version`, `start`, `end`, `state` (`outage` or `available`), `basis`
  (`continuous_observation` for eligibility), `evidence`; an outage must
  additionally have `event` with `receipt_id`, exact `reference` and separate
  `link_evidence`. An availability observation has `event: null`. Each accepted
  observation must fit the exact asset version and, for an outage, the closed
  provider event; milestones, forecasts, aggregate accounts and out-of-scope
  records cannot establish continuous coverage.
- Each evidence reference has `source_id`, exact `sha256` and a nonempty
  reviewed `locator`; its source must be in the verified lock. The provider
  receipt and original provider resources cannot serve as their own independent
  corroboration. Outage observation and event-link evidence must refer to
  different bytes. Byte inequality is not proof of institutional independence:
  that remains a human review gate.

## Deterministic calculation

For each unit and window, union repeated same-state intervals, clip to the
declared window, and separately count outage, availability, unknown and conflict
seconds. The four states conserve the entire window. Conflict is unresolved, not
available or outage. No report is not evidence of continuous availability. The
model's conditional lower bound is population times definite outage seconds; the
upper bound adds all unknown and conflict seconds. Units with missing counts
have null bounds. Regional aggregation is permitted only for the exact reviewed
disjoint partition with a known matching total and fully time-supported counts.
The result is **conditional assigned-service exposure person-seconds**, not
actual person-hours lost, healthcare inaccessibility, a causal effect,
resilience, or reliability. These empirical fields remain null; the result
cannot confer publication permission or analytical admission. The sensitivity
windows must be selected and locked before interpretation.

Example execution (after independent plan and source admission review, with the
existing repository-pinned runtime):

```sh
.venv/bin/python tools/outage_validation.py --offline \
  --plan /outside/repo/reviewed-plan.json \
  --plan-sha256 TRUSTED_PLAN_SHA256 \
  --source-root /outside/repo/retained-inputs \
  --output /outside/repo/new-diagnostic.json
.venv/bin/python tests/test_outage_validation.py -v
```

Outputs are created exclusively at fresh destinations outside Git; the CLI does
not print row-level evidence or identifiers. The test suite constructs complete
synthetic source locks and plans on temporary storage; it supplies working
examples of the exact input shape. The existing explicit verifier inventory does
not yet include this new test file. Track 15 must integrate it into the existing
continuation profile and reconcile the exact current tools inventory through its
incumbent owner before protected receiving. Do not overwrite historical receipt
digests or detector findings.

## Verification of the initial supplement (preserved baseline)

- Locally used Python 3.13.5; the required repository-local 3.15.1 is
  unavailable here. GitHub DNS prevented a fresh checkout and the full
  repository suite could not be executed. The unchanged dependency files were
  retrieved at main `b9948ed6a791588675c418e4de89a2c0c73df60f` and their actual
  local Git blob hashes matched: `tools/edition_bytes.py` =
  `3d4390971f9a41407ea86aef6c0f31cc0cd7d995`, `tools/source_readiness.py` =
  `9d756be50eac23858c581662f2b00e7b616795bc`. They are not included in the
  patch.
- Final focused suite: 39 tests passed, including 900 independent brute-force
  interval-oracle comparisons, exact CLI replay, refused overwrite, source
  corruption, provider rights, missingness, explicit zero, conflicts,
  cross-version and temporal limits. Retained original missing-module red run,
  guard failures, capture precision error and missing-total failure; one early
  test hit the prior stability guard and was corrected to isolate the intended
  original-byte guard.
- Retained-source compatibility: the earlier Track 08 archive digests and both
  producer receipt digests were verified, and all six original resource-file
  identities checked. Vodafone seven held, Optus five held, zero promoted
  records. This is private integrity/qualification compatibility with prior
  producer outputs, not raw-parser rerun, full actual-source plan execution,
  source-permission review or independent review of this increment. No original
  source or row-level output enters the patch.

## Receiving handoff

Append a bounded supplement to the existing Track 08 PR-3 / Track 12 PR-2 and
PR-3 plans after the incumbent integration review, retaining their empirical
blockers. Do not replace active source-admission PRs or add another integrator.
Recheck main, PR #72 and PR #78, exact source digests and shared path ownership;
apply the three-file patch only in the authorised existing work-package lane.
Run the focused test under Python 3.15.1, the whole declared verification suite,
independent review and all hosted gates on the actual receiving tree. Review the
trusted plan's source semantics, native support and partition independently
before using any positive real-data diagnostic. No new data permission, provider
contact, outage-universe completeness, first restoration, population exposure,
or operational conclusion follows from software qualification. Existing source
and scientific gates remain open.

## NBN source-quality continuation — 21 December 2026

Existing TRACK-08-PR-3 now has an executable, offline diagnostic for the
retained
NBN register edition family. This extends the same local supplement, not the
active PR #78 identity work or PR #72 healthcare admission. No provider request,
new source acquisition, analytical-use permission or publication follows.

`--nbn-manifest` accepts `nbn_outage_capture_v1` with four named retained
HTTP capture receipts (`csv`, `landing_page`, `terms_asset`, `reporting_rules`),
plus separate `rights.research_copy`, `rights.analytical_use` and
`rights.redistribution` statuses. Each receipt uses the existing acquisition
fields `path`, `url`, `final_url`, `status`, `bytes`, `sha256`,
`retrieved_at_utc` and `headers`. The manifest itself is hash-locked. Exact
source URLs, successful capture status, bounded original bytes, declared
encoding and content length where applicable are checked before parsing. The
retained-source-review status records the previously authorised private review
boundary, not a new permission for analysis. The adapter accepts only the
reviewed NBN CSV schema and the identified displayed HTML table, refuses
incomplete tables, duplicate references, missing or extra rows, altered
columns and any disagreement of whitespace-normalized row content. It does not
infer complete register or outage-universe coverage from two agreeing editions.

The quality diagnostics use the native AEST/AEDT labels and UTC elapsed time;
strict `HH.MM` comparison is a documented diagnostic hypothesis, not an
assumption that every source duration follows that representation. Other
representations are held for clarification. Invalid calendar dates, future
closed events, impossible chronology, nonpositive elapsed intervals and
missing native context are explicit flags. Source-text counts, reported zero,
unknown, suppressed and not applicable are distinct; services or premises are
never summed or promoted to people. All `nbn_outage_local_review_v1` events
carry `source_record_qualified: false`. The downstream validation refuses
attempted promotion even when a manifest claims that analytical rights are
permitted. The Optus and Vodafone boundaries are unchanged. Original provider
record-level output stays outside Git.

```sh
.venv/bin/python tools/outage_validation.py --offline \
  --nbn-manifest /outside/repo/nbn-capture-manifest.json \
  --manifest-sha256 TRUSTED_MANIFEST_SHA256 \
  --source-root /outside/repo/retained-inputs \
  --output /outside/repo/new-nbn-review.json
```

### Actual bounded replay

The previously retained private Track 08 source archive SHA-256
`b4a18a80cd37bab255bc21e64b2f5a73509e893db7b433f69f10540ab5ece95c`
and independent review archive SHA-256
`dc68bcd1588d12613bfe0058ed13d8994ff43427791506a11873bbbca9c5cba7`
were verified, without substituting the lost later HTML edition. All four
original resource identities were verified against their acquisition receipts.

- CSV: 70,442 bytes, SHA-256
  `821720d2703b3e04d98e610313bae177e4bb2b4fc509628d03cff6486aaf7b7f`.
- Retained HTML: 491,416 bytes, SHA-256
  `752461225f32c0cc6961632529802616e265f0f40d66eecd5ae3ee7701dce678`.
- Terms: 357,073 bytes, SHA-256
  `c9063ee05b922b28d82222a373be1f001a0d1da27bfd114e856f191cc20bddc9`.
- Reporting rules: 242,492 bytes, SHA-256
  `ead5593a0f9055928571dcfff79ddfcd1fe7ef6ae7eddf401ab5f2538cd6294a`.

The adapter independently recalculates 44 matched references and exact
normalized row agreement. Eleven records have quality flags: eight ambiguous
duration representations, two disagreements under the strict interpretation,
and one invalid publication date. The exact per-record flag identities agree
with the retained independent review (SHA-256
`71fab4b2604b9ed487e076a84280f2108278a35a07b2c1d4b94baa79b8678150`).
Two offline CLI invocations produced byte-identical output SHA-256
`faabb436e16d41c1e54f52349145e441361cecab77eba602f9e9e8f672f85125`.
All 44 remain held; none was analytically admitted. Original rights decisions,
source provenance, raw bodies and the old review remain unchanged. This is the
same implementation author comparing against prior independent source review,
not independent review of the new implementation.

The prior 39 tests were reproduced on Python 3.13.5 with exact upstream helper
blobs. The new 12 NBN tests failed before the implementation was added, then
passed. Two subsequent tests exercise the complete downstream held-record
replay and missingness flags, including the retained red missing-context case.
The final focused suite has **53 passing tests, zero failures or skips**,
retaining
the original 900 brute-force interval-oracle comparisons. The CLI tests cover
hash/edition checks, non-overwrite behaviour and no row-level stdout.

### Receiving boundary

The cumulative patch retains only the same three previously proposed paths.
Current observed main is `b9948ed6a791588675c418e4de89a2c0c73df60f`;
PR #72 is `5852aded764bb4976c2ae3356fe6e6f1b024be82`, PR #78 is
`5d685b810c55061684db84e5310b672bb054ec89`. Both have completed code and
security
review and each has one failed `continuation-contracts` check (16 succeeded,
12 conditionally skipped). Their heads are preserved. The two helper blobs
match each of these remote trees. No shared inventory/profile changes, PR
restarts or merges were made. Track 15 retains reconciliation of the source
inventory and explicit test registration. The incumbent must still qualify
Python 3.15.1, complete independent review, full repository checks and receiving
CI; no full clone or approved authenticated CLI was available here. Later
provider formats, including Vocus with unavailable original bytes, remain
separately held. No scientifically identified outage or resilience estimate
is produced.
