# Track 02 source admission and facility handoff

The first adapter accepts a bounded **hospital reporting-unit** release. It
supplies independently usable, versioned facility rows for Tracks 03 and 04. It
does not depend on the care-access estimator, a workforce extract, a
utilization extract or Track 01.

## Three separately attributed inputs

| Role | Qualified input | Meaning and admission |
| --- | --- | --- |
| Hospital identity | [AIHW MyHospitals API](https://www.aihw.gov.au/hospitals/other-resources/myhospitals-api), API 1.6.4.0, data version 2026120902 | The full acquired response contains 1,168 hospital reporting units. Five explicitly selected codes are mapped. `closed=false` means **not marked closed**, and the dataset upload date is not a facility verification date. |
| Modelled location | [QSpatial infrastructure areas, layer 220](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Structure/PhysicalInfrastructure/FeatureServer/220), metadata revision 18 February 2026 | Five hospital-ground polygons have declared GDA2020 / EPSG:7844. Native projection to EPSG:9473, point-on-surface and transformation back produce a representative site point. This is not a verified entrance. |
| Reviewed identity mapping | Locally authored, hash-bound mapping of the two exact source objects | Four exact names and one official alias establish the joins. The [Mossman source page](https://www.performance.health.qld.gov.au/view-performance-by-facility/hospitals/mossman) explicitly identifies Mossman Multipurpose Health Service as Mossman Hospital. No fuzzy or proximity-only match is admitted. |

The selected reporting-unit codes are H0494 (Cairns), H0503 (Mareeba), H0504
(Mossman), H0502 (Innisfail) and H0491 (Atherton). The original reporting-unit
code is the stable source identity; it is not a separately supplied clinical
service identifier. `facility_version` binds the source release, original row,
reviewed mapping and location revision. PFI identifies the QSpatial feature and
UFI its part.

The API's latitude and longitude have no qualified source datum in the
inspected documentation. They remain in the admission record as raw attributes
and are never assigned a CRS by assumption. A selected hospital without a
reviewed, valid location remains in `admission.json`; it is excluded from
canonical `facility` points. Missing location is not absent service.

## Dates, unknowns and completeness

All five selected facilities retain unknown capability, hours, location
accuracy, verification date and validity dates. QSpatial attribute/feature
dates concern the infrastructure source or imagery; cartographic scale is not
positional accuracy. Neither source proves a staffed emergency department,
24-hour service, appointment availability, accessible entrance, pharmacy,
primary-care service or telehealth capability.

The importer preserves all 1,168 original rows and each selection/admission
reason in a separate artifact. Forty-six source records are marked closed and
have null coordinate pairs; the five selected records are not marked closed.
Historical closed facilities can be retained in a qualified fixture while
current access selection excludes them. Two distinct services at one location
remain distinct records, and duplicate source identifiers are rejected.

## Rights

The exact AIHW resource notice says CC BY 3.0. The current
[AIHW policy](https://www.aihw.gov.au/copyright) has a CC BY 4.0 default with
resource-specific precedence. Both are retained in the hashed terms snapshot;
the general policy does not overwrite the resource notice. QSpatial's exact
resource metadata grants CC BY 4.0 with Queensland attribution. The identity
mapping embeds an official alias page for local verification and retains
conditional redistribution.

Consequently, the combined source package and the first analytical report are
qualified for **local review**. Code licensing does not grant source-data
redistribution rights. Raw source snapshots and real derived data remain
outside Git. Source, terms, mapping and dependency hashes are checked before
and after execution; attribution is inherited through the full dependency
closure.

## Facility-only downstream contract

Use the accepted `facility` 0.1.0 schema, with exact
`(facility_id, facility_version)` references in routes. The package contains
`bundle.json`, physical Parquet, `admission.json` and `manifest.json`. The
manifest binds the three inputs, exact terms, native runtime, code identity and
original source dates. A downstream consumer can select the facility-only
package without receiving care-access results or utilization context.

The canonical geometry is a qualified modelled point on hospital grounds.
Existing unknown fields must remain unknown. Accepting this milestone does not
certify complete hospital coverage, other service classes, clinical readiness
or current road access. See the
[follow-on register](../conductor/archive/track_02_care_access_20261214/follow-ons.md)
for separate source adapters.
