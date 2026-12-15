# Track04 GA historical-fire source admission

These notes describe a bounded source cohort and its admission policy. They contain metadata only; the original response, metadata, terms snapshots and native evidence remain outside Git. Relative preservation paths identify the separate evidence collection. Source qualification and production acceptance are distinct receipts.

## Original query and source grain

The [GA Digital Atlas item](https://www.arcgis.com/sharing/rest/content/items/8f7e2ae98cdd40feacfc06e001615243?f=pjson) binds the reviewed Historical Bushfire Extents 2020–25 service and layer 3. The original query selects custodian state `QLD (Queensland)` and intersection with the GDA94 envelope `145.60,-17.05,145.85,-16.75`. It retains whole features with no simplification or server-side datum conversion. Count, ID, attribute and full-feature responses agree on 19 features; a terminal response is empty and before/after item/layer metadata match.

This is complete for the captured query. It is not a complete Cairns LGA, Queensland fire or incident census, and a spatial query cannot retrieve unlocated features. All 19 `fire_id` values are null. Layer, object ID and global ID identify source features; they do not establish independent events or cross-release identity. No automatic incident deduplication is justified.

The wire dictionary has 16 attributes. `ignition_date` and `extinguish_date` are native Date fields with length 8; `capture_date` is a nullable String with length 200. Date storage width does not establish operational precision. Strict type, width, domain and default drift checks remain enabled.

## Admission and time policy

The original cohort contains 6 bushfire, 12 prescribed-burn and 1 unknown-type feature. Conservative admission retains 15 canonical features: 5 bushfire, 9 prescribed burn and 1 unknown. Three self-intersecting polygons (`6468`, `6842`, `6866`) and a separate reversed-date feature (`5829`) are preserved as four audit exclusions. Original source bytes remain the full 19-feature response. There is no geometry repair, date swapping or rewritten 15-feature publisher input. Equal source dates also fail the strictly ordered interval gate; they do not become an invented instant or duration.

The nominal product period is 1 July 2020 through 30 June 2025 inclusive; selected ignition dates span 2020–2023. Date fields are declared UTC epoch milliseconds, while operational precision is unknown. Historical perimeters and source dates do not establish continuously active fire or outage durations. The date-only publication citation and conflicting metadata update/template information are retained separately from event dates.

## Actual datum conversion

The canonical geometry is GDA2020/EPSG:7844 MultiPolygon after the exact reviewed EPSG:8048 GDA94/EPSG:4283 transformation. Native conversion is offline, grid-free, non-ballpark and uses the pinned pipeline. Independent controls distinguish transformation from relabelling. GDAL/system PROJ is 9.6.0; DuckDB Spatial embeds PROJ 9.1.1. The operation's 0.01 m accuracy is not a claim about source boundary accuracy, which remains unknown. The source's published area/perimeter values, including zeros, are preserved separately from computed geometry measures.

## Rights and analytical limits

The [resource metadata](https://www.arcgis.com/sharing/rest/content/items/8f7e2ae98cdd40feacfc06e001615243/info/metadata/metadata.xml?format=default&output=html) identifies [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Retain Commonwealth/Geoscience Australia and Queensland QPWS attribution, changes, exclusions and no endorsement. The original source/terms receipts are pinned by hash.

Prescribed burns, bushfires and unknown types remain separate. Exposure intersection alone does not establish telecom, power or backhaul failure; road closure; hospital readiness; loss probability; outage duration; or person-hours lost. The real pilot must remain historical exposure-only unless another typed scenario is supported by separately admitted evidence.

The earlier source-only qualification passed 50 checks. Production native acceptance separately passed **55 checks: 44 synthetic and 11 public**, with driver return code 0 and empty stderr. The accepted public bundle contains 15 valid, nonempty canonical geometries with all 1,012 admitted source vertices conserved, alongside the full 19-feature audit and four explicit exclusions. The verified manifest records code commit `537251a6110db7b15995a23827d4400338dc0481`, `build_source_dirty:false` and executable SHA256 `0d3f4d21d4f59ec62c4c6ae53862cdafffefd17e3f8c29c91f32006f0a556e30`. The qualified driver SHA256 is `d66dd3c6930fd268ef2c62a4d540fd195d768cb8b9d386f4eb4759b2faf88fa2`. Its final correction casts a bounded native aggregate to BIGINT because the pinned engine serializes HUGEINT as a JSON string; production bytes did not change for that correction. Earlier failures remain preserved. These checks qualify source import, not downstream exposure or outage analysis.

## Acquisition count and preservation

Count one original analytical response with 19 features. Count/ID/terminal/metadata and terms responses are supporting evidence, while native GeoPackages, canonical output and audits are derivatives. The CC BY 4.0 legal text was reused unchanged from the Track03 capture, rather than counted as another acquisition.

| Preserved artifact | SHA256 |
|---|---|
| `track04-sources/ga-fire-history/qld-fnq-features-000.json` | `bf88fa2381a38e554fec247bee5452299665cfd64cc52c3cc31fd86d27621bb2` |
| `track04-sources/ga-fire-history/source-receipt.json` | `7a81ed10cb6b22acb5ae983f7d2653c4367a374e8855f9d315d9f82c88f5a7d9` |
| `track04-sources/ga-fire-history/terms-snapshot.json` | `ec27ee8cff537dba2947f190b17f50235d3f01fd680493e030208fc0cc928fd4` |
| `track04-sources/ga-fire-history/field-dictionary.json` | `382a579958214a56ca35ea85b494ce5395f1dddb95c8a8d01c1e0f6c7e721b9a` |
| `track04-sources/ga-fire-history/native-response.schema.json` | `812ada179b3995af40fd77d592185e7c0cf1b542486ef0994e859ed683deb371` |
| `track04-sources/ga-fire-history/qualification.json` | `a35a5145d1002cee45f1e37079d41791872015f3b03fe44c13e25290804d98b7` |
| `track04-sources/ga-fire-history/admission-review.json` | `dec192b2430294b35f3c82c8dd28f50c1e6fd61c76686dd2d3f4db58ceccefa2` |
| `track04-sources/ga-fire-history/native-operation.json` | `cd5905030a8d32db5ddc3eabdea35dcc5f6729dd502bcca9104dd9d6eaf995f6` |
| `track04-sources/ga-fire-history/acquisition-index.json` | `c3add5d444fe932ca4efba69c4fb97e5be922c78b9c4bbadf33afcd863ae3308` |
| `track04-sources/ga-fire-history/handoff.json` | `0b4a5875c75cf795e716dd9761463db62f4d994859fa37a97a8fd36111b7854b` |

## Accepted native evidence

| Preserved artifact | SHA256 |
|---|---|
| `track04-import-qualification/accepted-p2-v2/qualification.json` | `740ee79b4b149683bd5c0b22f06daf56212703065ec43361c59da1856f311d95` |
| `track04-import-qualification/accepted-p2-v2-invocation.json` | `12f47f6a80bb457a8ddcc4cc711336a085844460629b85b48b0999eb7675055c` |
| `track04-import-qualification/accepted-p2-v2-handoff.json` | `526c49fb7083372c173a14ad985823e62f4a61b0b0d5a0ddc59c81d7689f9404` |
| `track04-import-qualification/accepted-p2-v2/public-ga-fire-history/bundle.json` | `f8b78e19642b81947d2c00903b9d21bfe1a506911abd61d5c9c8008f1aaf5590` |
| `track04-import-qualification/accepted-p2-v2/public-ga-fire-history/manifest.json` | `c9cd30f839958b8f55d1c6b495d1f245cca3c4414c78045fc85a7dc0bcdc7fc1` |
| `track04-import-qualification/accepted-p2-v2/public-ga-fire-history/hazard_extent.parquet` | `f5be15986783e471beccb2807a10704138022301623bd237b8e3444785df6c4e` |
| `track04-import-qualification/accepted-p2-v2/public-ga-fire-history/admission.json` | `9b24cbde7141485fdf4eae987eab84b5293d04e9da911c3cf340e748e8c48a39` |
| `track04-import-qualification/accepted-p2-v2/public-ga-fire-history/native-operation.json` | `221e77c138dbe9186efb249dedacae2bccbb343d580d2d2a9179588c5a5f2570` |

## Separate downstream exposure qualification

The [P3 receipt](../conductor/verification/track-04/p3-disaster-analysis.json) subsequently qualified native exposure/conditional analysis and the separately frozen public historical-footprint pilot. It reuses the unchanged accepted 15-feature bundle and full 19-feature audit. None of 117 predetermined origin/facility/road objects intersects the admitted features. This adds no new source download, incident identity, carrier-outage evidence or engineering dependency. The separate [P4 report receipt](../conductor/verification/track-04/p4-disaster-report.json) qualifies local reporting and exact replay of that unchanged cohort. It does not add a source or an outage observation; see [completion scope](track-04-completion.md).
