# Study 05. What would keep services reachable during Cyclone Jasper?

**Scope.** Compare counterfactual network configurations during the
13–18 December 2023 Jasper window in the six FNQ statistical areas.
Use local Queensland calendar days, including both endpoints, and
convert to half-open UTC intervals for matching. Retain 11–16 November
2023 as a measurement context window. It cannot identify a no-storm trend.

## Service and timing

Define a service as the ability to complete a specified remote consultation
path from an origin to an available clinical endpoint. Require an active
access link, viable power and backhaul, and an available endpoint during
the same interval. Distinguish this from road access to an open facility.
A working emergency call path cannot establish video support. Preserve
provider, service, site, clock basis, event interval, uncertainty bounds,
duplicate IDs and correlated failure domains separately. Use an explicit
manifest of eligible origin-service pairs and its coverage intervals.
Do not add affected-customer counts across providers.

Freeze the remote service class, battery capacity, demand and eligible
pairs before replay. The primary contrast is backup power minus baseline
in unavailable remote minutes per pair. Negative values favour backup.
Use the identical nonempty pair set and the same at-risk intervals per
pair in both arms. Measure elapsed seconds divided by 60 without rounding
endpoints. Union unavailable intervals per pair, sum across pairs and
divide by the number of pairs. Exclude off-risk time in both arms.

Treat unobserved time and uncertain restoration as unresolved within the
frame. Count only definite outages for the lower value L in each arm,
then add the unresolved minutes for its upper value U. Report the interval
[L_backup − U_base, U_backup − L_base] for the difference. If event clocks
cannot be reconciled or the at-risk frame is unknown, withhold the contrast.

Separately divide pair-minutes when neither remote nor road access works
by total at-risk pair-minutes, using the intersection of both outages.
If one path works, the pair is reachable. Otherwise bracket uncertain
joint states as above. Leave a zero denominator undefined. Never convert
these durations to person-hours without an accepted population denominator.

## Scenario comparison

Track 19 owns the cascade. Track 23 owns removal of single and paired
failure domains. Compare no removal, power only, road only, shared backhaul
and correlated loss. Hold demand and topology fixed between alternatives.
Check shared dependencies by hand on a tiny network before simulation.
Vary battery autonomy and restoration order under matched random draws.
Report path redundancy and the distribution of interruption duration.
A model draw quantifies assumptions. It does not validate observed timing.

**Current decision.** Keep the scenario comparison separate from observed
disruption. Gauges, flood classifications, utility exclusions, road notices
and building repairs cannot supply the missing provider intervals or
at-risk frame. Tracks 08, 12 and 22 retain those requirements. Do not
attribute a clinical event to the storm or assume a restoration date.
