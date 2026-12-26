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

Use conditions on 31 August 2023 before the clean comparison begins.
Require independently dated evidence of no earlier local anticipation or
change. Freeze device class, eligible networks and service definition
before extraction. Dependence is the share of residents in origins where
3G was the only verified supported service across those networks. Use
resident counts on that date. Divide known dependent residents by all
residents for the lower bound and add unresolved residents to the
numerator for the upper bound. Report these bounds for incomplete areas,
excluding them from cut selection and the primary contrast. Exclude
missing or nonpositive population totals. Spectrum assignments and
announcements cannot verify local dependence or switch-off dates.

On this complete national baseline frame, take unweighted type 7 quartiles.
Use SA3s at or above the upper quartile and at or below the lower quartile.
Withhold if the cuts coincide. Freeze both cuts before examining outcomes.
For the regional example use independently locked national cuts and check
them during the national replay. Revoke any inconsistent classification.
Keep continuous dose, excluded areas and denominator coverage visible.

## Estimation gate

Use September, October and November 2023 before closure and November and
December 2024 afterwards. Exclude December 2023 through October 2024
inclusive. Require each pre-month entirely before local anticipation and
each post-month entirely after verified completion. Exclude areas with
uncertain timing, earlier changes or later completion that intersect these
windows. Do not replace missing months. These fixed months use the minimum
periods for a descriptive comparison. They cannot address seasonality.

For each outcome separately, keep the identical set of SA3s across
all five months. Require observed item counts and a compatible positive
publisher resident estimate at each month's midpoint, matched to service
recipients by residence. Define midpoint as the 15th day. Withhold if this
support is unavailable. Never infer suppressed counts. Count independent
clusters after all exclusions on the retained extreme groups only.
Link areas with common assignment or correlated failure, including shared
operator shocks, into connected components fixed without outcome values.
Require at least 20 components and at least five entirely in each extreme
group. Count a mixed component once overall and in neither group floor.
Report cluster composition and missingness first.

For each area and month multiply total eligible attendances by 1,000 and
divide by that month's residents. Take the unweighted mean of the two
post rates minus the mean of the three pre rates. Report the equal-area
mean change among high-dose areas minus that among low-dose areas.
State whether low-dose areas also lost service. This contrast cannot
identify closure versus no closure. Define neighbours from pre-period
shared boundaries and separately from overlapping coverage. Repeat after
excluding low-dose areas adjacent to high-dose areas by each definition,
keeping the cuts fixed and repeating all support checks.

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
