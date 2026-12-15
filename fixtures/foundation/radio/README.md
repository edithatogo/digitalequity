# Technical RRL import qualification

The CSV files are entirely synthetic. The site ID `00123` deliberately exercises text identity and leading zeros. There are two transmitters, one receiver, two licence categories, one known power and one unknown power. Independent expectations are in `expected.json`.

```sh
target/debug/dhe --runtime runtime.local.json --offline import rrl --job fixtures/foundation/radio/job.json --output /absolute/new/output-directory
```

The fixture's 10 W EIRP becomes 40 dBm using 10 log10(W) + 30. Missing EIRP and missing tilt remain null with `unknown` statuses. ACMA's source negative tilt denotes downtilt, so -4 degrees becomes canonical +4 degrees. Azimuth 360 degrees becomes 0 degrees. `SITE_PRECISION=Unknown` remains unknown. The receiver is excluded and counted. The fixed point-to-point licence category remains visible in diagnostics rather than being treated as a mobile cell.

## Bounded source boundary

The importer accepts three explicit technical CSV projections with all fields read as text:

| Role | Exact admitted columns |
| --- | --- |
| sites | SITE_ID, LATITUDE, LONGITUDE, SITE_PRECISION, STATE |
| devices | SDD_ID, LICENCE_NO, DEVICE_REGISTRATION_IDENTIFIER, EFL_ID, SITE_ID, DEVICE_TYPE, FREQUENCY, BANDWIDTH, EIRP, EIRP_UNIT, HEIGHT, AZIMUTH, TILT, AUTHORISATION_DATE, SV_ID, SS_ID |
| licences | LICENCE_NO, LICENCE_TYPE_NAME, LICENCE_CATEGORY_NAME, DATE_ISSUED, DATE_OF_EFFECT, DATE_OF_EXPIRY, STATUS_TEXT, SV_ID, SS_ID |

Every listed field is present, with empty cells where unknown. Any other column is rejected before import, including client names, addresses and contact details. IDs are qualified with immutable source-release IDs. Spectrum device registration identifiers and apparatus EFL identifiers are preferred; the nonpersistent SDD_ID is explicitly a release-scoped fallback. Duplicate identities and unmatched licences fail.

The official [Spectra format dictionary](https://cdn.acma.gov.au/offline-rrl/doc/Summary_of_Spectra_RRL_Format.xlsx) identifies SITE coordinates as GDA94 (EPSG:4283). CSV has no embedded CRS; this fixed publisher schema, rather than a caller's relabelling, establishes the datum. Real RRL inputs require EPSG:4283. Synthetic fixtures alone may declare EPSG:7844. The exact technical column allowlist contains XY only; coordinates must be finite and within the Australian datum area of use before native GDAL processing.

The qualified datum operation is the explicit grid-free EPSG:8048 Helmert pipeline, recorded in the typed manifest with its published 0.01 m operation accuracy. This number does not replace site positional precision. The bounded actual source example has `SITE_PRECISION=Within 10 metres`. Missing grids and other pipelines fail; no ballpark fallback is admitted. The independent control is GDA94 (153.041099,-27.491391) to GDA2020 (153.04110502977048,-27.49137844673896), with 1e-10 degree numerical comparison tolerance.

Frequency is documented in Hz. The observed dictionary does not establish the bandwidth unit sufficiently for this adapter: canonical bandwidth stays null unless a separate explicit Hz unit-evidence parameter is supplied. The synthetic fixture supplies that evidence; the actual bounded RRL example does not. EIRP describes licensed maximum power, not measured emission. The [ACMA transmitter form](https://www.acma.gov.au/sites/default/files/2019-11/R072-device-details-for-transmitters.pdf) supplies height units and tilt sign. Raw licence effect and expiry dates stay in diagnostics; canonical expiry is unknown because a half-open endpoint convention has not been established.

The public source is the [daily RRL download](https://www.acma.gov.au/radiocomms-licence-data), governed by the [ACMA data licence](https://cdn.acma.gov.au/offline-rrl/doc/LICENCE.TXT), not a Creative Commons grant. The bounded example was projected from technical ZIP member ranges with ETag, range, hash and selection receipts. The full archive and CLIENT member were not downloaded. There is no claim that the derivative CSV hash is the full-archive hash. Exact required attribution is retained: “Based on Australian Communications and Media Authority information”.

Licensed locations and device rows do not prove commissioning, an active mobile service or independent live cells. The development driver checks these limits, unknown units, power conversion, exclusion counts, leading zeros, prohibited columns, zero-watt rejection and unmatched licence rejection. Source assets and terms are separately hashed before the native run.
