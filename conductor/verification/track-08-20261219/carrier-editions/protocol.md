# Track 08 carrier inventory challenge

This supplemental specification precedes the full cohort linkage. Prior
inspection included the two Optus cases, their apparent coordinate
discrepancy, a Telstra shared identifier and anomalous Telstra 2021 years.
This is a descriptive check within the existing public source review.

## Frozen question

Of the 17 matched regional programme sites, including both Optus cases, how
many have a same-carrier deployment record in a January inventory before the
first day of the programme completion month? Retain the full denominator and
distinguish missing or ambiguous evidence from negative evidence. Separately
check inventory evidence before the end of June 2019. Ask whether an earlier
edition with the same identifier disagrees spatially with a later match.

## Rules before linkage

- Use the reviewed regional ID projection and the complete Queensland
  programme file. Compare programme latitude and longitude attributes to
  the ACCC annual Optus and Telstra site tables, 2018 through 2026 where
  available. Keep each edition separate, including revised 2020 and 2021.
- Require carrier, reporting year, at least one affirmative mobile band
  excluding IoT alone, and agreement on both coordinates rounded to five
  decimal places using decimal half-even. Require an unambiguous match in
  both directions including other Queensland projects. Never pick a nearest
  point. Four-place agreement is a sensitivity screen only.
- For the main check require an unambiguous carrier and RFNSA identifier,
  explicit federal mobile black spot funding and the corresponding round.
  Treat priority locations separately as the programme's third round.
  Quarantine conflicting identifiers, malformed years and duplicates.
  Preserve coordinate-only matches before 2020 as candidates only.
- For stable identifiers check discrepant coordinates separately across
  editions. Another operator with that identifier cannot establish the
  grantee's deployment. Co-funding fields describe linkage, not timing.
- Report aggregate support only. Neither deployment, programme completion,
  co-location nor an announcement identifies first retail service. Do not
  change treatment, controls, outcomes, coverage or inference. Withhold
  maps, coordinates, row extracts and original assets from version control.

## Secondary rounding diagnostic

After inspecting the Optus series and the 2021 Telstra linkage, the latter
file showed 8,707 of 10,766 rows with four latitude and three longitude
decimal places. For same-carrier, same-round identifiers already anchored
by a strict match elsewhere, count discrepant 2021 Telstra records also
consistent with this coarser representation. Use decimal half-even on the
programme values and require exact equality with the published numbers.
Do not extend matches, assert a rounding process or move timing bounds.
