# Study 02. When do digital and physical barriers coincide?

**Design.** A descriptive, area-level, two-by-two comparison of access to
general practice in calendar 2024. The unit is an Australian LGA in a
single verified boundary edition matching the 2024 digital collection.
Start from a complete government frame fixed before classifying access.
Retain non-spatial and unmatched codes as explicit exclusions. For the
regional exercise use only LGAs wholly contained in the six-SA3 selection
under an accepted exact containment crosswalk. If none can be established,
defer the regional comparison. Do not transfer health rates across supports.

## Measurements

- Physical barrier P. Fix departure at 09:00 origin local time on the
  second Wednesday of each month in 2024. Keep public holidays and apply
  the actual opening calendar at arrival. Use an independently validated
  one-way road journey to the nearest active, publicly accessible GP open
  at arrival, including destinations outside the LGA. Use one supported
  origin per population cell and a matching resident count on each date.
  A verified absence of any reachable GP exceeds the time threshold.
  Treat missing routes and unknown service schedules as unresolved.
  Sum resident-months over 30 minutes away and divide by all resident-months
  across the twelve dates. P is high at or above 20%.
- Digital barrier D. Use the modelled 2024 ADII_DASHBOARD Access dimension.
  Match state, provider map identifier, wave and metric on verified LGA
  support. Keep all four conflicting NT14 values withheld. The ADII_2025
  report series cannot supply these scores. D is high below the unweighted
  national 25th percentile of available compatible LGA scores. Use type 7
  interpolation at rank 1 + (n − 1)p. Ties stay above the cut. Require
  at least two distinct supported scores. Check the regional frame first.
  Use an independently frozen national reference cut for that frame and
  validate the cut in the national replay. Withdraw the regional
  classification if it differs. Access is an index dimension. It does not
  measure successful indoor video calls.
- Report the Affordability and Digital Ability dimensions separately, each
  with its own cut. Also report validated joint upload and round-trip
  measurements and appointment availability separately where supported.
  Do not use these to impute D or to form a composite. Without a qualifying
  joint measurement, connectivity remains unknown.

## Analysis and refusal rules

For P, bracket the share by assigning every unresolved resident-month
first below and then above the travel threshold. Classify only if both
bounds imply the same P status. If a monthly total is unknown or
inconsistent, or if the annual resident-month denominator is zero,
leave P unclassified. Where known, allocate any unlocated population
within the total to the unresolved count. An observed zero monthly
population contributes no weight.
Require exact provider identifier, vintage, period and geographic extent for
D. If the national LGA support is unverified, no digital cut can be fixed.

Within LGAs with both flags, estimate the fraction with P and D high.
Report all four counts divided by the same paired LGA count. The two
discordant cells describe potential substitution, without establishing use
or an effect. For a fixed cut and eligible full frame of N LGAs, bound
the fraction with both barriers by the known dual count divided by N and
that count plus all unresolved LGAs divided by N. This conservative upper
bound can include LGAs known to lack one barrier. Leave zero denominators
undefined. Repeat the paired and bound calculations with the sum of
the twelve resident counts for each LGA as its weight. Divide by the sum
of the weights in the corresponding frame. Withhold a weighted result
if any required weight is missing or its denominator is zero. A
resident-weighted area share still describes places.

Vary journey cutoffs to 20 and 45 minutes, share cutoffs to 10% and 30%,
and digital quantiles to 0.20 and 0.33, one at a time. Keep the reference
score frame fixed. Repeat all seven classifications on the intersection
of resolved LGA pairs across all seven definitions. Separately report
all available pairs and full-frame bounds under each definition to show
coverage changes. If survey design or replicate weights are missing,
report sensitivity ranges only. Do not infer survey precision from area
counts.

**Current decision.** Hold the joint estimate. Tracks 07, 09, 13 and 22
must supply the digital geography key, GP status and observed travel
validation. The name collision diagnostic in Study 01 cannot provide any
of these. A missing pair says nothing about absence of double exclusion.
