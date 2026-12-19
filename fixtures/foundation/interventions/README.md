# MBSP event-date qualification

This fixture contains four synthetic funded locations and separate synthetic
event evidence. Each event has its own date or half-open uncertainty interval.
`expected.json` contains the independent results.

```sh
target/debug/dhe --runtime runtime.local.json --offline import interventions \
  --job fixtures/foundation/interventions/job.json --output \
  /absolute/new/output-directory
```

Funded ID — Independent expected result

- **SYN-01** — Award 2020-01-02; unknown location and unknown
  commissioning/service start
- **SYN-02** — Award 2020-01-02 and construction 2021-04-16; service start
  unknown
- **SYN-03** — Commissioning 2022-10-05; service start only known within
  [2022-11-01, 2022-12-01)
- **SYN-04** — Commissioning and service start 2022-06-15, independently
  evidenced from the 2020 award

There is one exact service-start date, one service-start interval and two
unknown starts. The publisher's generic `Completion_Date` is retained in
diagnostics, including parsed month bounds where possible, but never promoted
to commissioning or activation. Funded or Complete status does not fill a
missing named event date. Year or month evidence never becomes an invented
exact first-day event.

## Admitted source interface

The input is a bounded local point GeoJSON from the
[MBSP funded-site service](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1),
carrying MBSP_ID, Round, Grantee, Site_Status and Completion_Date. Its
[asset-specific terms](https://spatial.infrastructure.gov.au/server/rest/services/Mobile_Black_Spot_Program_Funded/MapServer/1/iteminfo?f=pjson)
explicitly grant CC BY 4.0. That decision applies to this asset; a different
catalogue's missing or conflicting licence is not silently upgraded. Source
bytes and terms are separately pinned. Actual acquired examples remain outside
Git.

Optional `event_evidence` is a separately receipted CSV with funded_site_id,
event, date, date_precision, interval_start, interval_end and evidence_url.
Events are award, construction, commissioned or service_start.
Duplicate/conflicting events, unknown funded-site keys, both date and interval
supplied, invalid dates and reversed intervals fail. The source evidence URL
and source-release ID remain in run diagnostics. Operator identity is populated
only from an explicit reviewed grantee mapping; no mapping is inferred.

Native source CRS and geometry are inspected before transformation. A null
location remains null; a present location must be a valid 2D point. Native GDAL
uses GDA2020 identity for the synthetic file or the explicitly qualified
inverse EPSG:8450 noop for real WGS84 ensemble source points, with at least 3 m
operation uncertainty and unknown source epoch. Source positional accuracy
remains unknown: the publisher's map suitability at 1:500,000 does not
establish metre precision. Other pipelines or grids fail until separately
qualified.

The public bounded example has five Queensland records marked Complete with
generic completion months. All five commissioning and service-start dates
remain unknown, as do position accuracy measures. The development driver
verifies this result, the synthetic 2020/2022 separation, partial-date
intervals, null coordinates, duplicate event rejection, missing funded-site
rejection and source 3D rejection.
