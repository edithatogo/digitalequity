# Study 06. Was telehealth activity different after 3G closure?

**Design eligibility.** Use the [Track 17 timing rules](../../../../docs/track-17-3g-shutdown-feasibility.md)
and Track 11 identification review. The target is a difference in changes
in monthly billed video GP attendances per 1,000 residents between areas
with higher and lower dependence on 3G before closure. Use phone services
as a separate outcome. Billing items measure services, not people.

Use ordinary ASGS2021 SA3s only where exposure, service geography and
resident population match. Require a constant item concordance or a
reviewed bridge. Use service month, distinct from processing month, and
a compatible resident denominator for each period. No postcode or state
series may stand in for an SA3. Track device replacement, changes in
item eligibility, alternative networks and other contemporaneous shocks.

## Exposure and event time

Freeze dependence before December 2023. Define it as the population share
in origins where 3G was the only verified supported service for the
specified device class across the eligible networks. Preserve unknown
device and geographic support. Licence assignments and national shutdown
announcements alone cannot establish local dependence or switch-off dates.
Use the top and bottom quartiles for the descriptive contrast, defined
on the eligible pre-period frame using unweighted type 7 quantiles. Include
boundary ties. If the cuts coincide, withhold the contrast. Retain the
continuous share and report missing dose separately.

Exclude December 2023 through October 2024 inclusive from the clean
comparison. Use November 2023 as the last possible clean reference month.
Start post follow-up in November 2024 only where local completion can be
verified. Extend exclusion for earlier anticipation or later completion.
Require shared clean periods with both strata observed, at least three
before and two after, at least 20 independently supported clusters overall
and at least five per extreme group. Cluster by the unit of common
assignment or correlated failure, accounting for shared operators.

## Estimation gate

Report a common-period panel and original missingness first. Do not
substitute zeros for suppressed observations. Compare equal-area changes
in the common clean windows. State whether a low-dose group also lost
service. Such a comparison does not identify the effect of closure versus
no closure. Define adjacent exposure from pre-period shared boundaries
and separately from overlapping coverage. Exclude contaminated controls in
sensitivity analysis. Use only pre-treatment support to define neighbours.

Track 23 may examine dose response and event-time contrasts only after
Track 11 accepts identification, timing and comparison support. Require
placebo leads, pre-trend sensitivity and explicit outcome bounds for
missingness. Never use the largest observed rate as a logical maximum.
Use staggered estimators only for verified staggered timing. Report
non-identification if common shocks, spillovers, timing or support remain
unresolved.

**Current decision.** No eligible matched panel. Existing later state
billing extracts do not establish service-month SA3 outcomes, and spectrum
records do not establish the treatment histories.
