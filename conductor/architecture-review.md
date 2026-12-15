# Australian Digital Health Equity — architectural review

**Review reference date:** 14 December 2026 (Australia/Brisbane).
**State:** architecture approved on 15 December 2026; [approval record](./architecture-approval.json).
**Repository destination:** local only, as requested.
**Implementation:** TRACK-00 PR-1 is complete; [verification receipt](./verification/track-00-pr-1.json). No research datasets ingested, spatial joins implemented or statistical models run.

## Recommendation

Proceed with one Rust CLI, DuckDB Spatial, GDAL/PROJ and GeoParquet/Parquet files. Use versioned source receipts and exact spatial contracts as a shared foundation, followed by six analytical modules. Keep national scope, with Queensland/Far North Queensland as the approved first validation geography. Use proven local statistical implementations when necessary rather than writing a new estimator solely to keep every calculation in Rust.

The Ponytail skill was applied to remove speculative infrastructure: no hosted GIS, PostGIS server, web application, custom geometry library, connector framework or mandatory H3 layer. Exact overlay and travel-time tables supply the first useful outputs. H3 and reachable-area polygons remain bounded enhancements with explicit acceptance conditions.

## Conductor installation

Canonical upstream: [gemini-cli-extensions/conductor](https://github.com/gemini-cli-extensions/conductor).
Submodule path: `skills/conductor`.
Pinned commit: `6e8f9a860bcdd6a2c423473c12e745200688c633`.
Workspace plugin link: `.agents/plugins/conductor` points to `../../skills/conductor`.

The submodule was installed and recursively initialised. Its actual setup/new-track SKILL.md files, workflow template and general style guide were read; its files are unmodified. The repository has the Conductor project index, product/guidelines/stack/workflow, master track registry and `index.md`, `spec.md`, `plan.md`, `metadata.json` for every track. The supplied brief authorises preparing all draft plans before this final review, so no plan is incorrectly marked approved or implemented.

## Architecture and execution order

The [architecture](./architecture.md) separates acquisition, canonical data, analysis and reporting. The [contracts](./contracts.md) define source and execution receipts; geographic keys/vintages; coverage regimes and domains; technical radio inventory; intervention timing; directed road/routing tables; service/workforce/utilisation tables; and owned analytical outputs.

TRACK-00 PR-1 accepts the shared contracts. All analytical PR-1 slices can then develop in parallel using synthetic fixtures. Real-data execution waits on the relevant foundation receipts. TRACK-03 and TRACK-04 additionally consume the facility receipt from TRACK-02 PR-2. There are no reverse dependencies or cycles. See the [33-slice register](./stacked-prs.md) and [machine-readable graph](./architecture-plan.json).

| Track | Principal datasets | Natural units / support | Key output | Planned PRs |
|---|---|---|---|---:|
| **00 — Foundation** | ABS geography/Census/SEIFA; MMM/PHN/PHA/ADII receipts; ACCC/carrier predictions; RRL; MBSP; OSM | Source-native units, MB-to-area crosswalks and directed roads | Validated, provenance-complete canonical inputs | 9 |
| **01 — Predicted versus observed coverage** | Historical ACCC and permitted standard tiers; national mobile audit; Ookla; limited M-Lab/OpenCellID roles | Individual test, tile or road segment; SA1/SA2/MMM/IRSD summaries only where supported | Source-specific discrepancy, evaluated population and unknown support | 4 |
| **02 — Care access and connectivity** | Verified facilities; conditional NHSD/workforce/MBS; OSM/OSRM; coverage | Population origins, 30/60-minute travel, supported area summaries | Population with both travel and connectivity concerns | 4 |
| **03 — Emergency corridors** | Jurisdiction geocoded crashes; roads; coverage; infrastructure; verified emergency facilities | Road segment/corridor; national BITRE aggregates separately | Trauma burden and predicted/observed connectivity gaps | 4 |
| **04 — Disaster continuity** | Hazards; public outage registers; sites; demographic vulnerability; routes/facilities | Scenario × population area / road / facility | Population potentially isolated and change in access | 4 |
| **05 — Indoor reception** | ELVIS/SRTM; permitted footprints; RRL; Census dwelling form | Building/terrain support to SA1 with allocation uncertainty | Attenuation scenarios; calibrated score only when validated | 4 |
| **06 — Infrastructure and outcomes** | Verified activation dates; historical coverage; PHIDU/AIHW/MBS | Outcome-native longitudinal areas, initially plausible annual SA3 PPH | Qualified group-time/event-study effect or explicit non-estimability | 4 |
| **Total** | | | **Planned review units; no GitHub PRs opened** | **33** |

Each slice identifies dependencies, inputs, outputs, proposed CLI commands, small numerical acceptance examples, rollback and a review checkpoint. Broad optional source families must be split into follow-on slices if their work ceases to be atomic.

## Findings that materially change the original assumptions

### Coverage standard and downloadable evidence

The ACMA instrument formally commenced on 1 April 2026, while public standardised maps were required by 30 June. The four categories are Good, Moderate, Basic and No Coverage. They describe predictive outdoor, ground-level coverage and do not establish indoor performance. Section 8(6) provides an extraction pathway for specified emergency/public bodies; it does not establish an unrestricted public bulk-data licence. Institutional eligibility and reuse terms would need verification. [Binding standard](https://www.legislation.gov.au/F2026L00381/asmade/2026-03-31/text/original/pdf); [ACMA explanation](https://www.acma.gov.au/mobile-network-coverage-maps-standard)

The September 2026 ACCC report explicitly uses 31 January 2026 data and says its maps do not reflect the standardised approach. The national audit publishes a non-alignment CSV, but its comparison uses historical ACCC maps. Neither should be silently relabelled post-standard evidence. [ACCC 2026 report](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2026); [audit data](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)

### CRS correction

EPSG:7844 is GDA2020 geographic. EPSG:3577 is **GDA94** Australian Albers; EPSG:9473 is the GDA2020 alternative. The approved correction uses 9473 for area analysis, with a correctly transformed 3577 compatibility derivative only when a source/interoperability requirement needs it. Use geodesic or appropriate local metric lengths, and network routing for travel times. [GA 3577 metadata](https://knowledge.dea.ga.gov.au/data/product/dea-coastlines/); [GA 9473 metadata](https://ecat.ga.gov.au/geonetwork/srv/api/records/fbf3327c-1b47-4690-b3c8-ed81072ba639?language=eng); [PROJ](https://proj.org/en/stable/operations/projections/aea.html)

### Access, licensing and native resolution

NHSD requires an integration agreement; the former GA service is deprecated and its replacement is not an unrestricted national fallback. Public data support useful initial hospital/corridor work, but an incomplete facility list cannot establish national GP/pharmacy access. PHIDU is CC BY-NC-SA 3.0 AU; Ookla is CC BY-NC-SA 4.0; ACMA RRL uses bespoke terms. All are represented separately in the [source register](./sources.md), with no blanket CC-BY assumption. [NHSD integration](https://about.healthdirect.gov.au/what-we-do/portfolio/nhsd/integration-hub/getting-started); [PHIDU](https://phidu.torrens.edu.au/social-health-atlases/data); [RRL terms](https://www.acma.gov.au/radiocomms-licence-data)

ASGS 2026 boundaries are available, but 2026 Census counts and SEIFA are not yet the analysis baseline. AIHW PPH, PHIDU and MBS outcomes retain their actual reference windows and geographic support; unsupported PHA/LGA/IARE/ILOC estimates are not created by disaggregating rates. [ABS release schedule](https://www.abs.gov.au/statistics/research/2026-census-topics-and-data-release-plan); [AIHW PPH data](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/data)

### What the proposed metrics can establish

The requested 5 Mbps upload/100 ms RTT pair is retained as a research scenario. Tile means do not reveal the probability that individual tests satisfy both thresholds. OpenCellID supplies cell-location evidence, not speed. A No Coverage polygon does not prove zero triple-zero reachability. MVNOs, MOCN sharing, colocated sites and common power/backhaul invalidate simple independent-network assumptions.

ABS dwelling structure does not supply building materials. Indoor scenarios therefore retain material uncertainty and leave a calibrated telehealth score null until validated. Causal estimates require actual activation dates, suitable controls, comparable outcomes and qualified estimators. A valid result can be a descriptive finding plus an explicit explanation of why the causal effect is not estimable. [ABS dwelling structure](https://www.abs.gov.au/census/guide-census-data/census-dictionary/2021/variables-topic/housing/dwelling-structure-strd); [ITU-R P.2109](https://www.itu.int/rec/R-REC-P.2109-2-202308-I/en); [Callaway–Sant'Anna](https://arxiv.org/abs/1803.09015)

## Review decisions

| Decision | Recommended choice | Current state |
|---|---|---|
| Runtime and module structure | Rust orchestration; local DuckDB/GDAL; files as contracts; proven local estimator if justified | Approved 15 December 2026 |
| Area CRS | EPSG:9473 for GDA2020 areas; documented 3577 compatibility derivative where needed; proper distance/routing methods | Approved correction; synthetic qualification in PR-1 |
| First acceptance geography | Queensland/Far North Queensland, keeping national contracts | Approved 15 December 2026 |
| Evidence policy | Unknown stays unknown; lawful source admission; descriptive/scenario/causal distinctions and source-native outcomes | Approved 15 December 2026 |
| Execution authority | Approve architecture, then authorise TRACK-00 PR-1 as the first implementation slice | Approved; all nine TRACK-00 slices and offline integration complete on 15 December 2026 |

## Verification and boundary of completion

The [bootstrap receipt](./bootstrap-receipt.json) records actual structural checks. It distinguishes link/metadata/DAG/Git verification from future spatial, statistical and runtime tests. No analytical correctness or live data availability is claimed from documentation checks.

**Approval received.** The user accepted these recommendations on 15 December 2026. The implementation plan now proceeds from TRACK-00 PR-1; the [approval record](./architecture-approval.json) preserves the accepted architecture revision and decisions.
