# Track 11 reviewed conditional preparation

Date: 20 December 2026, Australia/Brisbane. Accepted source baseline:
`221369dba5d91396bc1950e50d7378754b9dec5f`.

**Both empirical studies remain on scientific hold.** This contribution
completes a bounded, independently reviewed preparation step. It does not
complete TRACK-11-PR-2, TRACK-11-PR-3 or Track 11.

## Delivered preparation

- [Statistical analysis plan](../../../docs/track-11-statistical-analysis-plan.md)
  and its
  [frozen conditional protocol](../../protocols/track-11-conditional-sap-20261220.json).
- [Health economic protocol](../../../docs/track-11-health-economic-protocol.md)
  with Mermaid decision and uncertainty diagrams, and its
  [machine-readable protocol](../../protocols/track-11-conditional-economics-20261220.json).
- [Current readiness input](../../protocols/track-11-study-readiness-20261220.json),
  compatible with the existing source-readiness reader.
- [Upstream reconciliation](upstream-reconciliation.json), binding 18 accepted
  receipts and distinguishing the original gate template from later evidence.
- [Independent calendar arithmetic](calendar-crosscheck.json),
  [Conductor review](review.json) and [execution record](execution.json).

The statistical protocol retains the actual independent-unit, calendar,
comparison, source-admission and inference requirements of the qualified
ModernDiD bridge. The six historical FNQ SA3s cannot satisfy the existing
20-independent-cluster floor. Site records and repeated years do not enlarge
the independent outcome sample.

The economic protocol specifies the contemplated availability intervention
and comparator, a proposed resource perspective, supported-horizon rules,
discount options, source-candidate dispositions, paired uncertainty and
conditional decision outputs. The Mermaid tree contains no fabricated
probability or asserted clinical state. No new model engine, estimator or
dependency is introduced.

## Evidence boundary

- **Family:** Causal
  - **Unresolved gates:** 9
  - **Current disposition:** Three insufficient and six missing. No identified
    treatment/comparison study.
- **Family:** Economic
  - **Unresolved gates:** 8
  - **Current disposition:** Two insufficient and six missing in the later
    evidence review. No defensible incremental cost/effect/utility calculation.

The older 18 December readiness template records all eight economic gates as
missing. Later accepted source reviews classify resource quantities and unit
costs as insufficient. This refinement supplies evidence about their limits;
it passes neither gate and leaves the older record intact.

Accepted bounded receipts are usable for their own preparation questions.
Whole upstream track completion is not required. New PHIDU pooled mortality
and national AIHW mortality checks do not supply an annual local comparison
panel. Programme milestones, nominations, absent funding flags, aggregate
spending, unmatched reimbursement prices and utility tariffs do not supply
the missing causal or economic inputs.

The protocols were prepared after outcome descriptions had been inspected.
They make no prospective preregistration claim. Independent technical review
of preparation is separate from scientific acceptance of an actual identified
design and admitted economic model.

## Verification and limitations

The independent reviewer executed 20 source-readiness tests and 12
economic-support tests under Python 3.15.1; all passed without skips.
Producer hashes were unchanged. Four preparatory documentation findings were
fixed and the exact final protocol blobs rechecked.

Independent arithmetic reproduced all 16 disputed-attribution subsets and
nine round profiles. Zero-anticipation support remains 13–15 conditional
site-years, including 8–10 partial-year pairs; one-year anticipation leaves
8–10 and 3–5 respectively. These are conditional calendar counts, not
assigned cohorts, probabilities or effect estimates.

The full continuation attempt reported 31 passing checks, including 30 test
suites, before the executor disconnected. Its final exit status and receipt
were not recovered. This is **not a full-profile pass**. A subsequent
wheel-only provisioning attempt could not resolve the pinned PyYAML version;
no runtime substitution was made. The [execution record](execution.json)
preserves the failed and interrupted attempts, observed results and remaining
verification requirements.

No Mermaid rendering, new native-estimator run, empirical economic model,
fresh original-source replay or scientific acceptance is claimed. All
empirical numerical results remain absent.

## Reproduce with the existing tools

Provision the declared environment using the
[verification guide](../../../docs/verification.md), then verify the actual
interpreter before executing:

```sh
.venv/bin/python --version
# Required: Python 3.15.1

.venv/bin/python -I -B tools/source_readiness.py --offline \
  --study-protocol conductor/protocols/track-11-study-readiness-20261220.json

make verify VERIFY_PROFILES=continuation \
  VERIFY_OUTPUT=/absolute/path/to/a/fresh/external/verification-directory
```

The current input must retain nine causal and eight economic blockers with
`not_estimable` statuses and null effect, ICER and QALY fields. A separate
21 December replay confirmed those held statuses. The original historical
execution record remains intact; the
[receiving receipt](../track-11-20261221/receiving-main.json)
verifies protected integration, not empirical study acceptance. Any future
passed gate additionally requires the existing
source-lock and source-root checks plus independent scientific review.

The calendar receipt contains its exact JavaScript enumeration. Its recorded
execution used the isolated V8 tool runtime. Running that arithmetic does not
replace source-byte reproduction or native scientific qualification.

## Received technical preparation — 21 December 2026

[PR #79](https://github.com/edithatogo/digitalequity/pull/79)
merged the reviewed contribution into main as
`9f0cdb7e905cb9cd47f2c2abcaf2298a2084c5ee`,
with tree `ef28f7ced9cade29586cad7d3444e00f3a511b82`. All eleven required
receiving-main
checks passed. The final PR head received code and security reviews. The
original 13 reviewed file blobs and the unrelated main files were preserved.
See the exact
[receiving acceptance receipt](../track-11-20261221/receiving-main.json).

A later standalone 21 December continuation run passed 68/68 checks and 832
tests without skips. Its full evidence bundle remains privately retained;
this does **not** rewrite the dated interrupted execution record above or
establish scientific qualification. The separate Track-15 maintenance
`observe-startup` failures are retained under that owner and are not among
the eleven protected Track-11 receiving contexts.

Source-qualified Track-13 radio/trajectory observations and unmerged Track-08
KMZ work do not establish accepted local exposure, counterfactual support,
independent historical health outcomes or intervention costs. Preserve all
nine causal and eight economic gate blockers, null estimates and the blocked
Track-11 PR-2/PR-3 status. No study or data publication is authorised.
