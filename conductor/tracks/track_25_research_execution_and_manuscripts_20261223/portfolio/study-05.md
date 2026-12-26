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

If admitted, the primary contrast is the change in unavailable service
minutes per eligible pair under an isolated backup-power intervention
versus the same scenario without it. Integrate the union of unavailable
intervals per pair over a common at-risk window. Keep censored restoration
and unobserved time explicit. Bound unobserved duration by counting it
first as available and then unavailable. With incompatible start or end
clocks, withhold the temporal contrast. Also report the fraction with
neither the remote nor road path available. Never convert these totals
to person-hours without a separately accepted population denominator.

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
