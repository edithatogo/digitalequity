# TRACK-00 — Core spatial and ingestion spine

## Research question and hypothesis

Can a versioned, locally reproducible combination of coverage predictions, statistical geography, population, disadvantage, infrastructure and routing support all six equity questions without conflating vintages, source permissions or measurement types?

Engineering hypothesis: one shared provenance/CRS/geography contract can support independent analytical modules and make invalid joins fail early. This is an engineering proposition, not a causal clinical hypothesis.

## Goals and non-goals

Provide shared, source-faithful tables and validation primitives. Separate source import from analytical methods. Make incomplete access or coverage explicit while permitting synthetic development. Do not implement any gap-specific score, patient linkage, service certification, remote compute dependency or general-purpose GIS platform.

## Sources and source-release mapping

| Source | Official discovery / exact portal | Cadence and native support | Admission constraints |
|---|---|---|---|
| ABS ASGS2021 and2026 | [2021 boundaries](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/digital-boundary-files), [2026 boundaries](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/digital-boundary-files) | Five-year editions, progressive and some annual non-ABS releases; MB/SA1/SA2/SA3/LGA/IARE/ILOC and others | Prefer GDA2020 GeoPackages; pin the published asset, not an unversioned live map service; territories and nonspatial codes retained |
| ABS Census counts / covariates | [Mesh Block counts](https://www.abs.gov.au/census/guide-census-data/mesh-block-counts/latest-release), [DataPacks](https://www.abs.gov.au/census/find-census-data/datapacks) | Census cycle; 2021 counts initially; MB population/dwellings, SA1+ detailed variables | Population reference and perturbation explicit; chronic conditions/disability assistance/older-alone measures have separate denominators |
| ABS SEIFA | [2021 methodology](https://www.abs.gov.au/methodologies/socio-economic-indexes-areas-seifa-australia-methodology/2021) | Census cycle; published area indices/deciles | National vs state ranking separate; deciles are area ranks, not population deciles or individual disadvantage |
| MMM / PHN | [Health Workforce Locator](https://www.health.gov.au/resources/apps-and-tools/health-workforce-locator), source-specific entries in [register](../../sources.md) | Release-specific classifications and administrative boundaries | Retain exact classification vintage; do not infer MMM from remoteness alone |
| PHIDU PHA and ADII | [PHIDU geography](https://phidu.torrens.edu.au/help-and-information/help-guides-and-faq/geographical-structures), [ADII reports/dashboard](https://digitalinclusionindex.org.au/download-reports/) | PHA release-specific; ADII survey waves/native reporting support | Noncommercial/share-alike restrictions and survey changes; no invented SA1 ADII |
| ACCC / standardised coverage | [ACCC mobile infrastructure reports](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report), [ACMA standard](https://www.acma.gov.au/mobile-network-coverage-maps-standard) | Annual ACCC reference snapshots; standard maps reviewed at least quarterly | Coverage publication date not observation date; public tier bulk polygons not presumed; lawful local file import is a conditional adapter |
| ACMA RRL | [Licence data and terms](https://www.acma.gov.au/radiocomms-licence-data) | Complete daily register; sites/transmitters, source technical accuracy | Bespoke licence, omit natural-person client info; transmitters may not represent live mobile service |
| MBSP and roads program | [MBSP](https://www.infrastructure.gov.au/media-communications/phone/mobile-services-and-coverage/mobile-black-spot-program), [source register](../../sources.md) | Funding round/quarterly catalogue updates; funded-site locations | Funding != commissioning; point precision and reuse permission need asset verification |
| OSM / OSRM | [OSM data rights](https://www.openstreetmap.org/copyright), [OSRM API](https://project-osrm.org/docs/v5.24.0/api/) | Selected extract snapshot; directed road segments and derived routes | ODbL attribution/derivative obligations; access/turn/ferry/seasonality; offline OSRM profile/extract hashes |

The initial specification was metadata-only. TRACK-00 now has bounded native qualification on exact ABS, MMM, ACCC, ACMA RRL, MBSP and OSM assets. The [source register](../../sources.md) and [source availability receipt](../../verification/track-00-source-availability.json) distinguish acquired bytes from conditional provider-specific sources. No national completeness or analytical-result claim follows from these bounded checks.

## Methods

Canonical geometry uses EPSG:7844; approved equal-area derivatives use EPSG:9473. EPSG:3577 is an optional GDA94 compatibility derivative with its explicit datum transform. Distances use a geodesic or locally appropriate metric CRS; drive times use the directed road graph. Preserve source CRS, operation accuracy and all grid dependencies in receipts. [Coordinate policy](../../tech-stack.md)

Population interpolation first uses official correspondences where suitable. Otherwise specify weights `w_ma = area(m intersect a)/area(m)` on declared eligible support and sum `P_a = sum_m P_m*w_ma`. Report uncovered weights and the uniform-within-MB assumption. Do not average standardised rates, SEIFA ranks or overlapping period outcomes as though they were counts.

Candidate spatial joins may use bounding boxes and optional conservative H3 coverings at resolution8, checked against resolution9 and exact overlay on edge/sliver fixtures. H3 centroids are not sufficient for lossless polygon joins. Evidence resolution never improves simply because the index does.

Coverage methods preserve separate host network, brand, wholesale footprint, technology, service and regulatory regime. Combine host-network availability only after partitioning overlapping tiers; unknown products do not become no coverage. Preserve maps describing January2026 as legacy even when published after June2026.

For routing, store time and reachability from population-support origins to verified service points. Apply snap-distance limits, directional access, turn restrictions, ferries and explicit unknown seasonal status. No-route results distinguish disconnected networks, unmapped roads and actual restrictions. OSRM has no native isochrone endpoint; travel-time tables are sufficient for the first policy metrics.

## Contracts and interfaces

Own [source_release, run_manifest, area, area_crosswalk, population, covariate, classification, coverage_domain, coverage_prediction, radio_site, radio_transmitter, intervention, road_edge and route_time](../../contracts.md). Track02 owns the facility receipt; TRACK00 routing accepts validated facility inputs without importing or redefining them.

Implemented CLI surface: `dhe contracts validate`, `dhe run`, `dhe import <source-family>`, `dhe crosswalk`, `dhe route table`, `dhe manifest verify`, `dhe offline-probe` and `dhe contract-schema`. Job files hold the source-specific mappings, references and regimes. Import jobs include their normalisation; separate generic `sources inspect`/`normalise` commands were unnecessary for the accepted bounded slices. Analytical commands require explicit offline mode and immutable output destinations. See the [runtime guide](../../../docs/foundation-runtime.md).

## Non-functional requirements

One locally executable CLI. Initial platform aspirations included Linux and macOS; actual runtime qualification is Linux x86_64 with kernel-enforced offline execution. macOS and Windows require equivalent enforcement and acceptance evidence before support is claimed; current execution fails closed there. Exact source and environment receipts; bounded memory via partitioned Parquet and engine spill rather than a national in-memory object graph. Data files remain outside Git. Local real-data performance targets must be measured on specified hardware; no fabricated benchmark or national runtime promise.

## Acceptance and edge cases

Shared checks cover CRS/axis inversion, invalid topology, tiny slivers, coastline water, islands, mixed vintages, missing numeric values, suppressed cells, zero-population polygons, duplicate MVNOs, overlapping carrier tiers, nonexhaustive footprints, missing commissioning dates and disconnected roads. Numerical examples appear in [contracts](../../contracts.md) and each PR below.

Successful foundation qualification requires a complete offline synthetic run with network access disabled, validated source and output receipts, deterministic sorted content, correct failure states and clear attribution. Real-data adapter qualification is source-specific; a blocked optional feed must not make unrelated canonical contracts unusable.

## Dependencies and review decisions

Only GATE-ARCH-01 precedes TRACK-00 PR-1. Nine PR slices implement the spine. Contracts make all analytical PR-1 slices independently reviewable; real-data runs wait on the exact receipts listed in their plans. [Stacked PR register](../../stacked-prs.md)

The CRS correction, first geography and bounded source scope were accepted in [architectural approval](../../architecture-approval.json). All nine bounded foundation slices and offline integration are complete. Track 01 has subsequently completed its four bounded slices; Tracks 02–06 remain planned. Optional provider adapters retain separate admission requirements.
