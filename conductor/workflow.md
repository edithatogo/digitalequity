# Project workflow

## Current gate and authority

**GATE-ARCH-01: approved on 15 December 2026 (Australia/Brisbane).** The user
accepted the recommendations for architecture commit
`dd047acd3d9a2355d76da058bbce307ea3c48ce9` with “Proceed with your
recommendations.” The [approval record](./architecture-approval.json) accepts
EPSG:9473 area analysis, EPSG:7844 canonical geometry, Rust orchestration,
Queensland/Far North Queensland first validation and local-only work. TRACK-00
PR-1 was the first implementation slice. The later instruction “Complete Track
00 using $conductor-implement” authorised its remaining work; all nine
foundation slices and offline integration are now complete. See the
[completion evidence](./verification/track-00-completion.json).

The user subsequently supplied
[edithatogo/digitalequity](https://github.com/edithatogo/digitalequity) on 15
December 2026 and reiterated completion of Track 00. This supplies the
repository destination for source delivery; it does not change offline
computation or source-data export rules. See
[repository destination](./repository-destination.json).

No task is complete merely because a specification exists. Mark only verified
implementation work complete; other slices retain their actual status. Do not
repeat the architectural approval request or invent extra confirmation gates
for routine work already authorised.

The supplied brief selects automatic draft preparation and one architectural
review. This takes precedence over Conductor's generic repeated interviews and
default application/deployment examples. The upstream submodule remains
unchanged. Ponytail supplies minimality and reuse principles; the explicit
stacked-PR rules below come from this project's brief, not an asserted feature
of the skill.

## Contract-first task lifecycle after approval

1. Read the project index, registry, selected track index, spec and plan;
   inspect Git status and existing owners.
2. Select one ready PR slice whose dependency contracts are accepted. Set its
   task `[~]` before work.
3. Write the smallest meaningful failing contract/invariant check, with
   synthetic data first. Then implement only enough to pass it. A
   documentation-only change uses link/schema inspection, not a test framework.
4. Verify the boundary affected by the change, offline behaviour and the
   relevant known-answer fixtures. Never call validation complete because code
   matches its own implementation.
5. Record results, input/output contract revisions, observed failures and any
   unresolved source limits. Mark `[x]` only with evidence.
6. Commit the coherent slice, update its plan and open a reviewable PR only
   when the repository destination and publication are authorised. Continue
   routine permitted work without repeated permission requests.

Markers: `[ ]` planned, `[~]` active, `[x]` verified complete, `[!]` blocked,
`[-]` deliberately omitted with reason. Conductor metadata values remain its
supported `new`, `in_progress`, `blocked`, `completed`, `cancelled`,
`archived`.

## Stacked PR discipline

Every PR has one concrete contract or behaviour, one responsible owner,
explicit prerequisite PR IDs, named inputs/outputs, acceptance fixtures,
compatibility policy and rollback. A child branch bases on its immediate
unmerged prerequisite; merge prerequisites before retargeting. Several
prerequisite branches must be merged into the common base before a dependent
slice lands. Do not use unrelated integration branches or circular
dependencies.

Target a diff small enough for one focused review; split further when an
independent source, capability or estimator would otherwise hide in the same
change. The planned source-import PRs identify their first bounded source;
optional source families become separate follow-on PRs if they exceed that
scope. No future data source is an excuse to build a generic plugin framework
now.

Inspect actual head SHA, required checks and review state before merge. Do not
force-push shared branches, bypass checks or modify protections. Revert through
a new commit and restore the preceding immutable data/contract receipt. Retire
an old contract only after consumers have migrated. Draft schemas are versioned
`0.1.0-draft`; the first accepted contract becomes `0.1.0`.

## Agent-panel review — authorised 23 December 2026

The project owner directs that prospective independent review gates use a
panel of agents rather than a lone reviewer. This applies to open and future
Conductor slices, source admission, methods, documentation, and receiving
PRs. Existing references to independent review mean the agent-panel
mechanism below; independence of numerical or source oracles is still
required. Historical receipts and approvals are not rewritten.

Use at least three distinct reviewer-agent executions, separate from the
implementing agent, with complementary responsibilities:

| Reviewer | Primary remit |
| --- | --- |
| Methods and substantive validity | Estimands, assumptions, inference, applicability, uncertainty and strength of claims; for documentation, consistency and acceptance boundaries |
| Evidence and data governance | Source identities, licences, provenance, geography/time support, missingness, disclosure, suppression and CARE requirements |
| Reproducibility and integration | Exact candidate and prerequisites, contracts, independent reference evidence, checks, replay, dependency ownership and receiving status |

Each agent reviews the same frozen candidate (exact commit/artifact hashes),
the relevant specification, actual results and acceptance gates. Record
the agent/run identifier, scope, evidence references, findings, explicit
pass/changes-required/blocked disposition, and review date. Agents submit
their own findings before reconciliation; multiple perspectives written
by one agent, multiple calls to the same review run, or an author self-check
do not constitute a panel.

The integrator records the consolidated decision, dissent, corrections
and their verification. All applicable material findings must be resolved;
a majority vote cannot override a failed evidence gate. If the candidate
changes, reconcile affected reviews against the new exact identity and
repeat the relevant checks; keep superseded receipts. Where distinct
review agents or their evidence are unavailable, retain the review hold
and state the missing role, rather than inventing approval.

This changes the review mechanism, not the scientific acceptance standard.
Required CI, branch protections, verified source rights, empirical
identification, independent numerical oracles, and actual governance or
human approvals required by law, ethics, CARE or platform policy remain
separate. Panel review is not authority to acquire restricted assets,
contact third parties, publish findings, or bypass any protected gate.
The panel operates within existing authorised public-data and local
execution boundaries; no new external services or spend is implied.

## Spatial and temporal quality gates

- Validate declared CRS, axis order, dimensionality, geometry type, finite
  coordinates, polygon validity, nonempty geometries and allowed extent. Reject
  unknown CRS. Record any repair and original/derived geometry hashes.
- Use separate canonical and analysis projections. A CRS assignment is not a
  transformation. Verify an independent control point, correct units and
  coordinate operation; pin grid files for offline use.
- Require primary-key uniqueness, foreign-key integrity, source release IDs,
  explicit units and null reasons. Every geography join includes its type and
  vintage.
- Crosswalks conserve population in their declared support, with uncovered mass
  reported. Test overlapping boundaries, water, tiny slivers, islands, zero
  population and missing totals. Do not use H3 centre membership as an exact
  intersection.
- Distinguish publication, retrieval, observation, activation and reference
  dates. Coverage regime is evidence-backed metadata, never inferred solely
  from publication after 30 June 2026.
- Keep missing, suppressed, not applicable, not licensed and observed zero
  distinct. Never interpolate suppressed outcomes or create a finer-resolution
  health observation by geometry intersection.

## Licences and attribution

Every source release records its exact licence/terms URL, archived terms
checksum when acquired, permitted use, attribution, access conditions and
redistribution decision. `access: public_download` is not
`licence: unrestricted`. No blanket CC-BY statement for ABS/ACCC/ACMA/PHIDU.

ABS public statistical products generally use CC-BY with exceptions; verify
each product. ACMA RRL has bespoke terms and restrictions concerning
natural-person client information; ingest only the necessary technical
site/transmitter fields. PHIDU uses CC BY-NC-SA 3.0 AU, Ookla open data CC
BY-NC-SA 4.0 and OSM ODbL. NHSD and Geoscape require separate terms/access. See
the [source register](./sources.md).

The Track 01 report command computes an input-licence provenance report and
permits numeric or geometry redistribution only where the resulting use is
supported. Keep incompatible or restricted derivatives separate; a manifest
does not erase share-alike or noncommercial obligations. Repository
code/document licensing is a separate future decision. Public raw snapshots and
derived outputs remain outside Git. Small synthetic fixtures and acceptance
receipts are versioned.

## Research validity and disclosure

Maintain source-specific suppression and consequential suppression; never
reverse engineer small cells. Respect effective sample size and clustered
observations. Report sampling coverage alongside a discrepancy estimate; no
crowd test is assumed representative of all residents.

Use preregistered estimands and sensitivity analyses. Research thresholds,
modelled scenarios and causal estimates have different evidence requirements.
Track-specific feasibility gates may yield descriptive results while leaving an
estimand unavailable. No patient-level records, device identifiers or
natural-person licence details belong in report outputs.

## Completion evidence

The [historical bootstrap receipt](./bootstrap-receipt.json) records the
design-only state on 14 December 2026. Its pending gate is superseded by the
dated [approval](./architecture-approval.json), not rewritten retroactively.

For each implementation slice, record actual commands, negative/positive
acceptance outcomes, exact input and code hashes, agent-panel review
receipts and remaining limits. Keep schema/fixture checks distinct from production
execution, real asset qualification and analytical validation. Reconcile plan
checkboxes, metadata, the machine-readable DAG and the master registry before
reporting completion.
