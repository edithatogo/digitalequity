# Track 02 care contracts, version 0.1.0

Track 02 adopts the accepted shared `facility`, `workforce_area` and `service_use_area` rows without changing their bytes or routing foreign keys. Its two additional rows are `care_origin` and `care_access`. These definitions extend the composed runtime contract; they do not replace shared definitions.

## Facility admission and independent handoff

The canonical facility key remains `(facility_id, facility_version)`. A source service is distinct from its location: co-located services retain distinct identifiers. MyHospitals identifies hospital reporting units, not their component GP, pharmacy, emergency, inpatient or other services. Where its reporting-unit code is reused in the required source identifier slots, the adapter must disclose that common hospital-level identifier basis in the admission receipt. It must not represent those aliases as separately supplied source service/location identifiers.

A canonical facility requires a qualified point in EPSG:7844. Null coordinates and coordinates with an undeclared datum remain in the immutable source and the versioned admission artifact, with their original status and exclusion reason. They cannot be assigned a CRS or silently moved to a different site. A separately qualified authoritative location source may supply a point only through a checked identity mapping, with both source releases and the mapping in the input closure. Neither an upload date nor a retrieval date is a facility verification date.

Unknown capability, opening hours, accuracy and validity dates remain null with their original status. Closed rows with qualified locations are retained as historical facilities and excluded from current selection. The raw source/admission receipt also retains unlocated closed rows. The facility-only output and receipt are independent of origins, travel, coverage and optional workforce or service-use data.

## Population origins

`care_origin` references the full native population key: area type, area code, geography version, population concept and reference period. Its point represents that declared population support, not a household or a patient location. `population_basis` identifies the source count or estimate; `sampling_weight` and population preserve the source mass; representative-point modelling is explicit. The initial origin generator supports a native projected point-on-surface baseline and a centroid sensitivity. Downstream routing must enforce the declared maximum road snap distance. A centroid outside its polygon is reported and is not implicitly treated as a populated road location.

## Access estimand and denominators

`care_access.metric_id` is always `predicted_joint_care_access_concern`. It is not a measured connectivity outcome or a clinical-readiness indicator. Each scenario declares the exact facility selection, routing graph/profile/scenario, population period, coverage source and scope, concern definition and strict travel threshold. The primary comparisons are duration **greater than** 1,800 and 3,600 seconds. Equal durations do not exceed the threshold.

For known population, the disjoint partition is:

`total = joint_flagged + travel_only + coverage_only + neither + unknown + unreachable`.

Joint evaluation requires a finite known minimum route and an explicit compatible coverage tier. `joint_fraction_evaluable` divides flagged population by this joint-evaluable denominator; `joint_fraction_total` divides it by all known population. A zero denominator produces a null fraction with `not_applicable` status.

`finite_route_evaluable_population` includes finite known routes even when coverage is unknown. `unknown_route_population` and `unknown_coverage_population` are diagnostic marginals and can overlap. `unknown_population` is their union among people not already classified as known unreachable. A known unreachable origin remains a separate car-access barrier with null duration; it is not assigned zero or infinite travel time. A missing candidate route prevents a confident minimum. No eligible facility yields unknown access, not proven unreachability.

If any origin's population is unavailable, aggregate population values and fractions are null, and `unknown_population_origins` records the missing support. Diagnostic known mass must be labelled as partial. Unknown population is never set to zero to make percentages calculable.

Only explicitly admitted standard tiers support Basic/No coverage and Moderate-inclusive calculations. A legacy carrier label, absent polygon or conflicting overlapping tiers remains unknown. No hospital-only selection implies complete primary-care access. Coverage and travel concern marginals are reported separately from the joint partition.

## Context and crosswalks

Workforce and service-use context retains its native canonical area/time grain. Headcount and FTE, services and patients, telephone and video remain distinct. Suppressed values remain null. Crosswalk allocation is limited to population mass with documented weights and uncovered mass; it never creates finer-resolution rates or individual outcomes.

The synthetic fixtures state the independent numerical oracles: 120 people, 50 flagged above 30 minutes, 20 above 60 minutes, 30 unknown throughout, and a separate 10-person unreachable case. Contract checks establish row semantics; production/native acceptance must establish computation and provenance.
