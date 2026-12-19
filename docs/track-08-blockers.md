# Track 08 remaining acceptance evidence

**18 December 2026 — keep the track active.** The timing and outage qualification
contracts are implemented and reviewed. The [plan](../conductor/tracks/track_08_intervention_history_20261218/plan.md)
still has unmet source and scientific requirements. The original specification
is retained; code execution and refusal tests do not complete those requirements.

## Gates and concrete next inputs

- **Gate** Historical asset identity
  - **Work completed** Original FNQROC pages reviewed; 17 exact
    programme/round/operator/locality/state matches admitted; 13 remain
    unresolved
  - **Evidence still required** Original corroboration for different spellings,
    operator conflicts and out-of-selection sites; no guessed aliases
- **Gate** Actual first service
  - **Work completed** Conservative upper-bound adjudication, conflict
    detection and lifecycle separation delivered; Irvinebank candidate retained
    but excluded
  - **Evidence still required** Source-specific permission for the candidate,
    or another permitted original record establishing first-service timing;
    relevant withdrawal/reversal history
- **Gate** Provider source quality
  - **Work completed** Official Vodafone CSV and terms retained with two
    captures and a pinned reporting instrument; seven records diagnosed
  - **Evidence still required** Explicit provider timezone evidence, corrected
    or explained durations/publication chronology, version/revision support and
    an independently evidenced intended release
- **Gate** Provider permission
  - **Work completed** Research-copy, analytical-use and redistribution
    decisions kept separate
  - **Evidence still required** A verified source-specific grant for the
    intended analytical use; publication permission remains a separate decision
- **Gate** Scenario validation
  - **Work completed** Native locality/postcode/service scope and reporting
    thresholds preserved; unsupported assignments refused
  - **Evidence still required** Predeclared event/asset matching, compatible
    independent asset evidence, observation windows/denominators and
    shared-event rules
- **Gate** Archive
  - **Work completed** Independent reviews completed and fixes verified;
    registry remains synchronized
  - **Evidence still required** Actual-source acceptance of the original timing
    and outage/scenario requirements, followed by final completion review

## Investigated timing alternatives

The [Telstra article](https://www.telstra.com.au/exchange/350-sites-on-air--and-more-to-come)
provides an Irvinebank candidate within 1 February–13 March 2018. Its original
HTML and [terms](https://www.telstra.com.au/terms-of-use) are retained, but the
intended analytical permission remains unreviewed. A separately reviewed FNQROC
identity supports the programme match; it does not establish the article's
rights. The candidate therefore cannot tighten the accepted upper bound.

[WA Hansard, 6 April 2016](https://www.parliament.wa.gov.au/hansard/daily/uh/2016-04-06/pdf/download#page=3)
contains an indexed Ajana February 2016 operational claim. Ordinary acquisition
of the original PDF and its copyright page returned HTTP 403. Indexed snippets
are discovery leads, not pinned original bytes, so the claim remains unadmitted.
An obtainable original PDF plus verified applicable terms would permit a fresh
review. Administrative programme schedules, council proposals and funding dates
remain unsuitable substitutes for first-service evidence.

## Investigated outage alternatives

| Source | Observed result | Disposition |
| --- | --- | --- |
| [Vodafone](https://www.vodafone.com.au/network/status/outage-register) | Complete seven-record CSV bodies retained; all clocks unzoned, four duration discrepancies and one publication-before-outage; second response cached | Implemented offline qualifier; zero admitted records |
| [Optus](https://www.optus.com.au/living-network/service-status/national-outage-register) | Five rendered cards of 318; a full export and resource-specific reuse permission were not established | Original bounded preview retained |
| [Vocus](https://www.vocus.com.au/help-and-support/historical-outage-register) | Native zone labels visible, but the observed direct CSV request returned HTTP 403 and reusable terms were not established | Discovery lead only |
| [Aussie Broadband export](https://abb.widen.net/content/rxaatsfryq/original/aussie-broadband-public-outage-register.csv) | One captured row, incomplete native context and unresolved analytical permission | No admitted source |
| [NBN register](https://www.nbnco.com.au/utility/major-significant-local-outages-register) | Downloadable 43-row CSV; ten rows fail narrow duration/date checks and applicable terms do not establish intended analysis permission | Source assessment retained; no additional provider framework added |

These alternatives do not supply the missing independent event-to-asset links
or observation denominator. A longer export alone would not establish empirical
resilience. The source assessments are bounded observations from retained
captures, not an assertion that no suitable dataset exists.

## Reviewable provider clarification request

The following information is needed from the provider or another authoritative
source before a revised export can be qualified:

1. State the timezone convention for every event endpoint, including
   daylight-saving transitions.
2. Explain or correct the four reported-duration discrepancies and the
   publication date that precedes its outage; retain revision provenance.
3. Identify the intended release, reporting coverage, record count and revision
   policy, including cached exports.
4. State permission for the proposed noncommercial research analysis separately
   from permission to redistribute original or derived records.
5. Identify available asset/network links and observation coverage that could
   support the defined validation scope.

No request has been sent. This document records the concrete unresolved evidence;
it does not assume that user approval can create a provider's data or rights.
All original source bytes and row-level derivatives remain outside Git and CI.
