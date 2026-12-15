# Outcome design and scientific interpretation

Track 06 separates a reproducible calculation from an identified empirical
effect. The first public pilot preserves AIHW potentially preventable
hospitalisations at their published SA3 support. Its mobile-program records do
not establish actual operational dates or a complete inventory of untreated
areas. The resulting public analysis is therefore descriptive and
`not_estimable`. This is a data-feasibility result, not a zero treatment effect.

## Frozen commissioning design

The initial estimand is the group-time average treatment effect among units
first exposed in cohort `g`, in the outcome's original units. Exposure is verified
infrastructure commissioning or service commencement. It is not a claim about
individual adoption, additional people connected, signal quality, indoor
reception, or realised mobile use. Cumulative operational site count is measured
in `sites`; it cannot be relabelled as population coverage.

The design is a separate immutable JSON file. Its exact byte checksum is supplied
in the job and in the registered contract definition. The CLI `--design` must
select that same file. A change to the outcome, native geography, cohort rule,
scope, periods, cluster assignment, weights, assumptions or sensitivity choices
requires a new design and output directory. The run records the design checksum,
qualified panel checksum, estimator version, runtime closure and output hashes.
Design preparation is completed before inspecting fitted effects.

All periods are consecutive, nonoverlapping financial or calendar years with
explicit half-open UTC bounds. Outcomes retain their source definitions and
boundary edition. A known operational day belongs to the period containing that
day. An interval crossing a period boundary cannot establish a unique cohort.
First exposure is absorbing within this first estimator's operating envelope;
reversal requires another qualified design. Funding, construction, completion
labels, coverage-map categories and missing inventory entries cannot supply
actual operational dates or untreated comparisons.

The admitted native producer first checks complete source-specific inventory
evidence. Its complete-inventory adapter is currently qualified for authored
synthetic fixtures only. Empirical inventory admission requires a separately
reviewed source adapter. Editing a design or declaring an area untreated cannot
override this source gate.

## Comparison and inference

The established [ModernDiD `att_gt` implementation](https://moderndid.readthedocs.io/en/stable/api/generated/multiperiod/moderndid.att_gt.html)
fits group-time effects using declared never-treated or not-yet-treated controls.
The [dynamic aggregation](https://moderndid.readthedocs.io/en/stable/api/generated/multiperiod/moderndid.aggte.html)
retains the actual contributing cohort weights at each event time. See the
[pinned estimator qualification](outcomes-estimator.md) for the exact method,
runtime and independent numerical checks.

The first bridge is an intercept-only doubly robust implementation, with no
adjustment covariates. Its substantive assumption is unconditional parallel
trends within the admitted comparison, together with the frozen anticipation
rule. Neither the method's name nor a passing numerical fixture supplies
adjustment for selective rollout or clinical service changes. Covariate-adjusted
and unmeasured-trend robustness designs require new qualification.

Production designs require at least three clean pre-periods, two post-periods,
20 distinct assignment clusters overall, and five treated and five comparison
clusters for each required group-time comparison. These are conservative
operational admission thresholds for this implementation, not a universal
power calculation or proof of valid inference. Upstream warnings, including
small-cluster warnings above these minima, remain visible. Unit count, cluster
count and cohort count are reported separately; repeating periods or copying
trajectories does not increase independent support.

Cluster identifiers and positive unit weights are frozen and constant over time.
A cluster cannot straddle treatment cohorts in this bridge. Assignment clusters
must reflect the intervention mechanism and justified spatial dependence.
Independence between clusters is an assumption requiring substantive review;
this implementation does not claim a spatial HAC correction. Prespecified
spillover exclusions identify actual areas to omit and disclose the loss of
support. No automatic distance buffer is asserted to eliminate contamination.

Inference uses either the qualified cluster-robust analytical calculation or a
seeded cluster multiplier bootstrap, with disclosed interval type and level.
The normalised reference period has no estimated uncertainty and is never
presented as an observed zero effect. Event-time composition can change at the
edges of the panel. Pre-period estimates and bands remain diagnostic; a failure
to reject pretrends does not prove parallel trends. An unavailable upstream
clustered Wald test remains unavailable.

## Prespecified sensitivity families

Each design declares all seven families, their exact parameters and rationale.
Every sensitivity reuses the source, outcome support and eligibility checks.
An unavailable alternative remains an explicit non-estimability result.

| Family | Interpretation and required support |
| --- | --- |
| Placebo timing | Earlier pseudo-treatment must use strictly pre-actual-treatment outcomes, including anticipation. Insufficient clean pre/post periods prevent the placebo fit. |
| Outcome lag | Delayed outcomes must retain a clean original baseline and valid controls. Shifting the cohort alone cannot make already-treated observations untreated. |
| Exposure threshold | A prespecified cumulative operational site-count threshold; this remains an infrastructure intensity scenario, not measured population coverage gain. |
| Spillover exclusion | Explicit area exclusions selected before effects are inspected; remaining treatment and comparison clusters must still pass the gates. |
| Geography | A separately qualified panel at its actual alternative native support is needed. Geometry intersection cannot create smaller-area health observations. |
| Measurement regime | A stable, evidence-backed regime is required. A map-standard change is not an intervention; an unqualified regime bridge cannot rescue mixed inputs. |
| Standardisation | Counts, crude rates and directly standardised rates remain separate outcomes with their own units and reference populations. An absent compatible alternative is recorded. |

## Public-pilot limits and policy use

The AIHW release is an area-of-usual-residence outcome. A mobile site location is
an infrastructure location; neither demonstrates that a resident used that site
or that healthcare was delivered there. Hospitalisation events are not unique
patients. Suppressed and not-applicable values retain their separate statuses;
they are not zero, interpolated values or recoverable cells to be inferred by
subtraction. Published standardised rates are preserved without reconstruction
from crude numerators and population totals.

Any later empirical design must examine selective rollout, pre-existing trends,
pandemic changes, MBS billing revisions, workforce and service changes,
migration, affordability, prepaid restrictions, fixed broadband and disasters.
The admitted pilot does not supply video/telephone modality cross-tabs. It does
not establish appropriate Indigenous-area aggregation or community acceptance.
Those interpretation and governance questions require relevant expert and
community participation before policy-grade conclusions.

The authored 30-unit production-shape fixture tests eligibility, orchestration
and numerical output. The smaller hand-computed fixture tests arithmetic.
Neither is empirical evidence, a power calculation for the Cairns pilot, or
human scientific acceptance. Engineering completion preserves these limits.
