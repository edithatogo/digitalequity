# Track04 disaster continuity contracts 0.1.0

These owned definitions extend shared 0.1.0 and reuse Track02 `care_origin`. They do not replace any shared table definition. `schema.json` defines every required field, type, nullable value and status; `catalogue.json` defines keys, foreign keys, physical geometry types and numeric measures.

| Table | Fields | Grain / geometry |
| --- | ---: | --- |
| `hazard_extent` | 45 | Source release, hazard identity, feature identity; nullable EPSG:7844 MultiPolygon or admitted raster receipt |
| `outage_event` | 42 | Source release, provider outage reference; nullable MultiPolygon with explicit spatial support |
| `infrastructure_dependency` | 33 | Dependency version, edge identity; nullable LineString with documented or declared scenario endpoints |
| `isolation_scenario` | 80 | Run, scenario, complete area key, service, access threshold, vulnerability stratum; exact shared-area MultiPolygon |

## Evidence and time

A source feature proxy is not an incident identifier. Historical observed extents cannot carry a future scenario, horizon or annual exceedance probability. Bushfire, prescribed burn and unknown source types remain separate. `source_properties` retains source attributes. `source_time_fields` retains native values and encoding even when canonical times cannot be admitted. Valid intervals are nonempty half-open UTC intervals. Equal or reversed endpoints cannot certify a duration; unknown source precision remains unknown. UTC epoch milliseconds are checked exactly against retained integers, without passing those integers through floating point.

For the first qualified GA fire-history importer, 19 original selected features are preserved in the source asset: 15 have valid geometry and ordered nonempty source dates, three have invalid geometry and one has reversed dates. The four exclusions stay in the admission audit; they are not silently repaired or reassigned. All source `fire_id` values are null in that bounded cohort. The reusable contract permits a separately qualified unknown-time exposure record, but that does not change the first adapter's conservative admission rule.

Outage duration is elapsed seconds between canonical UTC endpoints. Retained source offsets must identify the same instants. `02:21` means 8,460 seconds only with a declared `hh:mm` encoding; an untagged `2.21` stays ambiguous. Provider reports and explicitly evidenced common events have different grains. Coarse locality references do not certify that every premise was affected, and missing service counts remain null separately for each service.

## Typed dependency logic

An asset requires **all required groups**. Inside a group, `all_of` requires every member and `any_of` requires one. Alternatives in different groups cannot substitute for each other. The group rule, required flag and topology-completeness declaration must be consistent across members.

Known false determines an `all_of` result and known true determines an `any_of` result even with incomplete other members. Otherwise incomplete membership or unknown upstream availability remains unknown. Known edges require admitted source/evidence; assumed edges require scenario and assumption identifiers. Unknown links do not acquire inferred endpoints. Facilities and roads retain exact versions; care origins, sites and transmitters must resolve to their canonical keys. RAN, backhaul, grid and battery asset identities are evidence/scenario references, not an invented canonical inventory or a nearest-neighbour linkage.

Shared RAN or power groups can fail together. Distinct host or carrier labels never establish physical independence or assign failure probabilities. Backup bounds use seconds. The 10-hour grid / 4-hour backup example is a stipulated 21,600-second service-outage window, not a measured site's battery runtime.

## Population and scenario semantics

Each isolation row retains complete native geography, population concept, reference period, basis and origin method. Its selected origins must match that native support. Known origin mass equals both baseline and scenario denominators. Any unknown origin population leaves the full denominator and loss counts null, while `partial_known_population` and `unknown_population_origins` preserve what is known. There is no hidden coarser allocation or vulnerability reweighting.

`mobile_loss` and `ground_route_loss` are **new losses**: baseline availability/eligible access AND absence after the scenario. Ground eligibility includes the declared travel-time threshold. Pre-existing ineligibility does not become a new loss. Unknown baseline or disrupted facts propagate through three-valued logic. Baseline/current deficits are separately named per-origin diagnostic facts, not silently substituted for these losses.

Mobile, ground and joint counts are distinct. Joint isolation is an intersection; logical lower/upper bounds are ordered, bounded by population, and consistent with the marginal losses and unknown population. These are support bounds, not statistical confidence intervals or probabilities. `hazard_exposure_screening` allows exposure bounds but has null/not-applicable loss, outage-duration and person-hour measures. Exposure does not prove an outage or assumed failure. All-modality healthcare isolation is never certified because other communications and care modalities remain unmeasured.

Vulnerability strata are not assumed to be disjoint. Marginals of 20 older people living alone and 30 people with chronic conditions among 40 people imply a supported union of 30–40, not 50. Reports retain strata separately and aggregate only comparable disjoint areas with the same vintage and denominator definition.

## Validation boundary

The independent Python oracle validates the authored reference and adversarial changes. `src/disaster_contracts.rs` adds production cross-row invariants after composed JSON Schema/key/status validation: exact native population support and geometry, duration/epoch consistency, typed references, group consistency, ordered bounds, source closure, intersection bounds and static route monotonicity. Neither validator reconstructs a spatial overlay, serving graph or route engine; those are separately qualified native operations.

The authored fixture and oracle demonstrate arithmetic and contract semantics only. Public source acquisition, native transforms, dependency evaluation, routing, report generation and external scientific review have distinct evidence and must not be inferred from this fixture's passing contract checks.
