# Track04 implementation, evidence and completion boundary

**Current status:** Completed, reviewed and archived. All four bounded implementation slices are accepted. P4 independently qualified local reporting through 24 native report checks (21 synthetic/negative and 3 public), 160 Rust tests, formatting and Clippy with warnings denied. The [completion receipt](../conductor/verification/track-04-completion.json) preserves the exact boundary; final receiving delivery/checks are recorded separately.

## What the bounded implementation answers

The workflow asks which selected populations could newly lose mobile service, eligible directed ground access to care, or both under explicit infrastructure assumptions, and which selected objects intersect admitted hazard footprints. It produces separate exposure and conditional-scenario results. It does not treat a footprint as a failed asset, a registered transmitter as live service, or a documented hospital location as clinical readiness.

The accepted source slice imports one bounded GA historical-fire vector cohort. The source response contains 19 original features; 15 are admitted, while three invalid geometries and one reversed interval remain in an explicit audit. The accepted analytical slice performs native geometry intersections, three-valued dependency evaluation, baseline/scenario access comparisons, conditional backup-duration arithmetic, and native-support vulnerability union bounds. The report implementation consumes exact verified producing runs and a matching protocol, independently recomputes aggregate arithmetic, and separates a portable aggregate directory from local geometry/evidence.

Real carrier-outage ingestion, retrospective empirical validation and raster adapters are **not implemented**. The `outage_event` contract and P1 raster/outage examples provide future admission rules only. Missing those sources does not invalidate an honestly labelled historical exposure result, but it prevents observed-resilience claims. Their scope and acceptance targets remain in the [follow-ons](../conductor/archive/track_04_disaster_continuity_20261214/follow-ons.md).

## Accepted evidence, kept separate

| Slice | Accepted scope | Evidence |
| --- | --- | --- |
| P1 | Four owned contracts and cross-row guards; 128 Rust tests, 37 independent Python checks and 74 actual CLI comparisons | [P1 receipt](../conductor/verification/track-04/p1-contracts.json) |
| P2 | One historical-fire vector source; 55 native checks, comprising 44 synthetic and 11 public; clean source `537251a6110db7b15995a23827d4400338dc0481` | [P2 receipt](../conductor/verification/track-04/p2-hazard-import.json), [source admission](track-04-sources.md) |
| P3 | Clean source `252c2ce38343b2e884026dad4a665603b2336bd9`; 143 Rust tests, 38 native checks, 49 clean producing manifests; separate public pilot/oracle/replay | [P3 receipt](../conductor/verification/track-04/p3-disaster-analysis.json) |
| P4 | Independently qualified local report, including formatting, privacy, rights and native map; 24 native checks (21 synthetic/negative and 3 public), 160 Rust tests and clean code gates | [P4 receipt](../conductor/verification/track-04/p4-disaster-report.json) |

### Exact accepted P4 identity

These values are read from the successful native qualification and checked against the frozen production executable and actual producing manifests. P3 producer identities retain their earlier source revision.

| Accepted identity or count | Recorded value |
| --- | --- |
| Clean P4 code commit | `799b8403232f33821bcb32d78fc2e5c76ea529b0` |
| P4 executable SHA256 | `9e19c15ab03c684c3112b7123160740f8f7956ca7029e4a7af25db3c0b1e6be3` |
| P4 native checks passed | `24` |
| P4 native qualification receipt SHA256 | `e7a71de1504f52883a40aaed5eac1c1659641a981fc582c65634e9c24fd2fb1d` |

The [final acceptance JSON](../conductor/verification/track-04/p4-disaster-report.json) and [completion record](../conductor/verification/track-04-completion.json) record implementation acceptance. Exact final receiving PR/check/merge results remain separate delivery evidence. Track04 remains in `conductor/tracks/`; no archive move is included.

## Public historical exposure result

The declared scenario uses selected historical footprints from the nominal July 2020–June 2025 product window and 2021 native population support. It is explicitly mixed-vintage. The protocol was frozen before metrics and retains the exact source, facility, road and origin dependencies.

| Selected support | Quantity | Interpretation |
| --- | ---: | --- |
| Native population origins | 2 | Point-on-surface representatives, not observed dwellings |
| MB `30182690000`, ASGS2021 | 94 observed source residents | Derived scenario population remains estimated |
| MB `30184210000`, ASGS2021 | 0 observed source residents | Known zero, not missing population |
| Hospital-ground points | 5 | Admitted locations, no inferred emergency entrance or readiness |
| Directed road-context rows | 110 | Exact selected existing graph rows, not 110 independently inferred physical corridors |
| Total selected objects | 117 | Fixed before hazard metrics |
| Admitted historical features | 15 | 5 bushfire, 9 prescribed burn and 1 unknown; feature proxies, not 15 independent incidents |
| Geometric intersections | 0 | No selected object intersects these admitted footprints |

Both native areas have representative-origin exposure bounds of **0–0**. A separate native query against the admitted source Parquet geometries agrees for all 117 objects. The output retains an explicit empty physical `infrastructure_dependency.parquet`, empty `required_host_ids`, and no failure model. Mobile/ground/joint loss, duration, person-hours and route-change fields remain **null/not_applicable**. Unknown scenario-outcome population is 94, while the count of origins with missing population is zero. These different unknowns are not conflated.

The primary and replay manifest verifications passed. Scientific projection SHA256 is `690783b3c3e710896adbdd8813549c2212612c29baa92d7e4f77face6f866be3` in both runs. Public bundle SHA256 is `3638361082ddabdf8edbf394de06fe4701bb70d5072fa23afe08caa91c0e66a8`; the independently captured public qualification receipt SHA256 is `98419997b6ba978a89262d05314b915453fbe1a9e26f3d72bb1748637f157737`. All paths and source closure are preserved in the [P3 receipt](../conductor/verification/track-04/p3-disaster-analysis.json).

No intersection is a statement about the selected geometry/feature membership. It does not show absence of all hazards, observed residential exposure, current service availability, regional completeness or zero service loss.

## Conditional and adversarial known answers

| Assessed fixture | Expected and accepted P3 result |
| --- | --- |
| X/Y/Z population 40/35/25; shared mobile loss for X/Y and new ground loss for Y | 75 mobile, 35 ground and 35 joint, from 100 people; joint is an intersection |
| Y’s serving relation unknown | Mobile 40–75, ground 35, joint 0–35; 35 unknown people |
| Baseline already unavailable | No newly lost service is manufactured from an unchanged deficit |
| Baseline unknown and scenario failed | Lower/upper uncertainty retained; baseline is not assumed connected |
| 8-hour grid loss / 12-hour backup | Zero stipulated power-loss duration |
| 16-hour grid loss / 12-hour backup, 75 newly losing mobile service | Four conditional hours, 300 person-hours |
| Older-alone 20 and chronic-condition 30 within 40 | Vulnerability union 30–40, never 50 distinct people |
| Unknown native source population | All three weighted origin populations remain unknown; partial subtotal 0 and three missing origins; full population-dependent totals null |
| Actual closure-only OSRM comparison | Exact original OSM/profile/helper/native-tool identity required; finite comparable route cannot improve; helper/tool changes rejected |

The simple backup window is qualified only for complete required `any_of` groups pairing the grid and backup leaves, with common start and stated load/recharge/restoration assumptions. It rejects unbacked/all-of/nonleaf/mixed-failure configurations. Direct disrupted care-origin states cannot bypass missing serving topology. Unknown or absent dependency evidence remains unknown.

The source precision and time checks, missing-population correction, empty-host exposure boundary, source-identity preservation and closure-tool regressions remain in their original receipts. Earlier failed evidence was not rewritten.

## Report contract and rights

P4 writes `report.md`, `summary.json`, `scenarios.csv`, `source-licences.json` and a portable manifest under `report/`. It verifies direct producing dependencies, immutable artifacts, exact protocol hash/settings and source input closure. It recalculates native population/new-loss/person-hour/vulnerability quantities before reporting them and aggregates only comparable disjoint areas. Different strata are not added into one unique-person total; outage durations are not summed across areas.

The formatter review found that the original Markdown omitted the primary exposure measure and CSV omitted statuses/partial mass. The fixes expose population bounds and actual periods, preserve all 20 numeric measure statuses and missing-origin counts, and summarize selected objects by type without identifiers or topology. Geometric hits stay separate from assessed exposure after temporal/quality checks. The native report gate passed these formatter cases, including public observed zero and the distinction between exposure-only not_applicable and conditional missing-population unknown.

`local-map/map.html` is an offline local analytical view of exact reporting-area polygons, outside the portable directory and hashed by the enclosing run. The portable report omits geometry, event/origin coordinates and network topology. Exact facility/version IDs remain provenance; the count-only object summary omits object identifiers. The map is not evacuation or operational-dispatch guidance.

Rights are fixed to `local_review`: inherited attribution, ODbL and conditional/no-derivatives terms remain disclosed, and no output redistribution licence is assigned. Public source access alone never authorizes broader publication. No automatic publication occurs.

## Review corrections and preserved evidence

The separate [P1 review addendum](../conductor/verification/track-04/p1-review-fixes.json) closes date-versus-instant validity parsing and duration/static-route guards under unknown population. It records 42 independent Python checks and 25/25 actual CLI cases; its integrated code gate passed 160 Rust tests. The original P1 receipt is unchanged.

The native map gate exposed a real DuckDB JSON boundary: `ST_AsGeoJSON` is serialized as an object by the pinned engine. An explicit SQL `CAST(... AS VARCHAR)` supplies the report's documented text boundary; a native probe checks equality with the original object after parsing. The preserved first failure was not recast as a pass.

The second interrupted report gate was a qualification-driver comparison error: shuffled producers legitimately retain different exact facility-receipt hashes. Driver-only commit `20300c534a1c573e01d0795c2632cd6c33b29a91` checks each actual receipt independently and excludes only that provenance field and scenario ID from scientific comparison. Production report bytes did not change for this correction. The final native gate passed; both earlier failures and diagnoses remain separate evidence.

## Scientific limits and next work

The scientific state remains `conditional_and_exposure_scenarios_not_empirically_validated`. No observed carrier outage, probability of failure, actual battery endurance, emergency-call success, real-time healthcare capacity or all-modality isolation has been validated. Further sources and methods require their own admitted bytes/terms, native support and meaningful acceptance tests. See the [runtime guide](disaster-runtime.md), [contracts](../contracts/track-04/0.1.0/README.md) and [follow-on register](../conductor/archive/track_04_disaster_continuity_20261214/follow-ons.md).

## Subsequent requested review and archive

The [formal review](reviews/track-04-archive-review.md) resolves six findings and preserves this original P4 acceptance identity. The [dated receipt](../conductor/verification/track-04-archive-review.json) records the corrected native gates; the track is now archived. All eight source/method follow-ons remain open.
