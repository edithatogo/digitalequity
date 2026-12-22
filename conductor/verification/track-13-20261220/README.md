# TRACK-13: original measurement qualification, 20 December 2026

**Source qualification is complete for the acquired CCI and GoTrack editions.
Empirical calibration and independent validation remain blocked.** No model was
fitted, no holdout was admitted and no measured accuracy, prediction error or
validated service score is reported. The existing scenario outputs retain their
meaning. TRACK-13-PR-2 and PR-3 must remain open; this contribution is not an
archival acceptance receipt.

This work builds on the
[calibration protocol](../../../docs/calibration-protocol.md),
the
[current track plan](../../tracks/track_13_empirical_calibration_20261218/plan.md)
and the retained 19 December public-source refusals. Base code is pinned to
`221369dba5d91396bc1950e50d7378754b9dec5f`. Archived Tracks 03 and 05 remain the
owners of the routing and indoor scenario implementations.

## Acquired observations and qualification

- **Original source:**
  [CCI indoor 5G experiments](https://github.com/CCI-NextG-Testbed/OTA_dataset_5G_srsRAN/tree/3d9a7854ab1c161081b4a19e3b50072df3179cd0)
  - **Acquired support:** Seven original files: worksheet, methods, repository
    licence and four trial logs; complete Git tree separately acquired
  - **Result:** Real radio measurements, held for unresolved identity, units,
    rights and model-input support
- **Original source:**
  [UCI GoTrack, DOI 10.24432/C54S5Z](https://archive.ics.uci.edu/dataset/354/gps+trajectories)
  - **Acquired support:** Original ZIP and RAR, both CSV members, catalogue,
    author thesis and licence snapshot
  - **Result:** Real GPS measurements, held for reference-journey timing,
    independence and geographic compatibility

### CCI indoor radio measurements

The [source lock](cci-source-lock.json) records revision, original paths, Git
blob
identities, sizes and SHA-256 digests. The
[offline result](cci-qualification.json)
distinguishes the complete **metadata inventory** from the seven acquired files;
it does not claim that all trial payloads were downloaded.

The original tree contains 361 trial paths but 347 different blob identities.
Thirteen repeated-blob groups comprise twelve pairs and one triplet. Ten groups
carry conflicting hardware, scenario, distance or direction labels. Two paths
also disagree with their filename direction. Two separately acquired logs,
labelled B210/S1/20ft and N310/S4/60ft, are byte-identical. Removing one
repeated
file cannot establish which experimental context is correct. Distinct blobs
are not counted as independent observations.

The worksheet supplies 360 labelled signal values across three radios, four
scenarios and three distances. Two further numeric cells have no trial labels;
their values equal neighbouring arithmetic means. Their intended role remains
unknown, and they do not enter the labelled denominator. The source README
describes filename distances as metres while the filenames and worksheet use
feet. The qualifier preserves that contradiction without conversion.

One acquired uplink log has 121 elapsed-time intervals spanning 120.40 seconds
and a receiver summary of the same run. Displayed byte amounts are rounded, so
they are not exact payload counters. One downlink CSV has 120 measurement-like
rows whose original intervals and transfer amounts were lost or shifted during
export. Its sender and receiver summaries do not create new samples. No
absolute collection dates or verified round-trip measurements were established.

The [original study](https://doi.org/10.1109/WCNC61545.2025.10978285) concerns a
controlled srsRAN/USRP indoor experiment. The retained source does not establish
matched outside measurements, building classification, entry angle, location
accuracy or FNQ representativeness sufficient for the existing models. The
repository contains GPL-3.0 text, but the separate scope of the dataset licence
is unstated. Local source inspection is retained; analytical admission and
record-level redistribution are held. No GPL assertion is silently transferred
to an independently licensed dataset.

### GoTrack reference-journey candidate

The [source admission receipt](gotrack-source-admission.json) records
acquisition,
exact archive/member hashes, attribution and source methods. The original
[author thesis](https://ri.ufs.br/bitstream/riufs/3384/1/MICHAEL_OLIVEIRA_CRUZ.pdf),
printed pages 59–61 and 77, describes volunteer smartphone recording in Aracaju,
Brazil, between September 2014 and January 2016. UCI declares CC BY 4.0 and
documents the point clock as GMT−3. The qualifier uses that fixed offset and
does not infer daylight-saving transitions.

The [native result](gotrack-qualification.json) contains 163 track records,
18,107 position records and 28 declared device identifiers: 87 car tracks and
76 bus tracks. Device identifiers are not verified counts of people. Intended
position sampling is five seconds for cars and ten for buses; the observed
median gaps are six and eleven seconds, respectively. The largest gap is 1,368
seconds. Recorded point times span 2014-09-13T10:24:32Z through
2016-01-19T16:01:47Z.

| Dependence or timing diagnostic | Result |
| --- | ---: |
| Repeated time-and-position contents within a track | 2 |
| Repeated time-and-position contents ignoring record identifiers | 2,836 |
| Repeated complete track time-and-position sets ignoring identifiers | 17 |
| Exact coordinate locations shared by tracks | 2,480 |
| Overlapping track-window pairs assigned to one device | 55 |
| Tracks with zero recorded position-time span | 10 |

These diagnostics establish risks to independence, not adjudicated counts of
duplicate physical journeys. The content fingerprint ignores renamed identifiers
and record order. It detects repeated recorded content; it does not prove that
nonidentical trajectories are spatially independent. Summary and point files
belong to the same observation family, as do repeated downloads of the archive.

The author documents duration in **minutes**, speed in km/h and distance in km.
All 163 rows satisfy the unscaled numeric relationship `speed * time = distance`
within an absolute tolerance of 0.000001 km. None satisfies the corresponding
minutes conversion. Under the documented units, 153 durations are shorter than
the recorded GPS spans. The qualifier records this dimensional contradiction;
it neither substitutes hours nor repairs the source. Exact decimal arithmetic
is an acquisition diagnostic, not a model-performance score.

First and last GPS fixes are not verified journey departure and arrival.
Positional accuracy, CRS, clock synchronisation, source-specific consent or
waiver review and a compatible historical route graph remain unqualified.
Brazilian observations do not validate the existing FNQ route network. Public
licensing and project governance are recorded separately; an absent consent
receipt is not a claim that the public dataset is unlawful.

## Other sources and unresolved acquisition

The [screening register](source-screening.json) records pinned Hugging Face
BerlinV2X and Porto mirrors, the NUWiNS road campaign, Coverage@CS-KAU, Santiago
NB-IoT and additional government/academic travel sources. Metadata-only leads
are not counted as acquired observations. A mirror's card licence does not
establish the rights of externally linked files. LFS pointer files are not
measurement archives. Aggregate OD matrices are not timed individual journeys.
Source-specific access failures and licence discrepancies remain visible. The
[Coverage@CS-KAU acquisition receipt](zenodo-admission.json) records the exact
DataCite response identifying CC BY 4.0 and the HTTP 403 responses preventing
measurement-archive acquisition. Outdoor transmitters measured indoors do not
establish a paired exterior reference.

The official [ITU-R P.2346-6](https://www.itu.int/pub/R-REP-P.2346-6-2026)
compiles building-entry measurements. The existing P.2109 model draws on the
P.2346 measurement family; an independently downloaded compilation is not
automatically independent validation. Its underlying development overlap and
reuse rights require qualification. The reviewed NTIA two-building comparison
provides aggregates, not an admitted observation-level holdout for this project.

## Existing models and conditions for evaluation

No propagation, entry-loss, coverage or routing implementation was replaced.
The existing P.2109-2 implementation is `src/indoor_analysis.rs` at the base
commit (Git blob `4da5e8a3080734f1309825b561d03e3c5364bb0a`); the existing
Australia routing profile is `tools/routing_profiles/australia-car-duration.lua`
(Git blob `c5b72f6a191773a4323a0f8bede00092961ab6a3`). These are code
references,
not newly frozen fitted models or empirical acceptance claims.

- **Evaluation target:** Physical propagation / building entry loss
  - **Missing observation support:** Verified radio configuration and units,
    compatible geometry and matched outside/inside power or loss; building and
    frequency/angle inputs; independence from model development
- **Evaluation target:** Service upload / RTT and coverage
  - **Missing observation support:** Same-episode indoor/outdoor service
    observations, known technology/device/time/position, measurement method,
    sampling and nonresponse; compatible coverage prediction edition
- **Evaluation target:** Routing / travel duration
  - **Missing observation support:** Independently timed and located
    departures/arrivals, verified units and route identity, compatible
    road-network edition and traffic context; independent journey/device/route
    families
- **Evaluation target:** Any fitted parameter and validation claim
  - **Missing observation support:** Admitted rights and methods, justified
    parameter, frozen baseline and protocol, sufficient independent calibration
    support and spatially and temporally disjoint unseen outcomes

The joint upload/RTT service contract is not imposed as a universal requirement
for physical RF model evaluation. Conversely, an RSSI experiment cannot by
itself validate upload or latency. No eligible observations support a meaningful
current-versus-baseline prediction comparison, calibration/discrimination
estimate, residual distribution, uncertainty interval or geographic subgroup
performance claim in this contribution; those outputs remain null.

The existing protocol is prospective. Historical public observations are not
intrinsically ineligible, but a retrospective study would need an explicitly
reviewed protocol frozen before outcome inspection and an appropriate unseen
holdout. Do not backdate that protocol or designate these already inspected
outcomes as blind validation. Repeated file releases, devices, sites,
overlapping
journeys, spatial aliases and shared model-development sources must remain in
one dependence family across any later partition. The source qualification
here freezes byte identities, not a calibration/validation split.

## Implementation, replay and review

The two small offline qualifiers reuse `edition_bytes.read_edition` and
`calibration_protocol` checks. CSV parsing, exact decimal arithmetic,
timestamps,
sets and pairwise checks within 163 tracks use the Python standard library.
No new dependency, neural model, routing engine or modelling platform was added.
The existing calibration and holdout modules are unchanged.

Set `RADIO_SOURCES` and `JOURNEY_SOURCES` to the external source directories
from the retained source-evidence archive. Use repository-local CPython 3.15.1:

```sh
.venv/bin/python -I -B tests/test_cci_measurements.py
.venv/bin/python -I -B tests/test_gotrack_measurements.py
.venv/bin/python -I -B tests/test_gotrack_measurements.py --sources "$JOURNEY_SOURCES"
.venv/bin/python -I -B tools/cci_measurements.py --offline --source-root "$RADIO_SOURCES"
.venv/bin/python -I -B tools/gotrack_measurements.py --offline --sources "$JOURNEY_SOURCES"
.venv/bin/python -I -B tests/test_calibration_protocol.py
.venv/bin/python -I -B tests/test_calibration_holdout.py
```

[Verification](verification.json) records **60 passing checks**: seven CCI
fixtures, eleven GoTrack fixtures, two original-source checks and forty existing
calibration/holdout tests. Both original-source CLI replays completed and their
output hashes matched the independent review. The fixtures address actual unit,
identity, repetition, malformed-input and source-byte failure modes. Raw GPS
coordinates, device tokens and network addresses are absent from the aggregate
outputs. [Independent review](review.md) separately reconciles source bytes and
numerical findings. Interrupted environment attempts are not counted as passing.

Raw source assets, extraction code and runtime logs remain outside Git. The
source receipts retain the distinction between verified byte identity and
unverified filesystem timestamps. The Git contribution contains code, tests,
compact qualification receipts and this explanation only.

The privately retained source archive is
`digitalequity-track13-source-evidence-20261220.zip` (3,252,742 bytes; SHA-256
`f16f9380b56fdeddef2fa6694282404328aaf77b6e642c2bc1ce24913d90c3ec`).
Its manifest verifies 45 source and execution-log files. It is not a public
measurement release. Reacquisition must match the source-specific locked bytes.

## Receiving handover

The existing integration owner retains PR #67, shared source-register
composition,
test-inventory registration and receiving verification. Add
`test_cci_measurements.py` and `test_gotrack_measurements.py` to the existing
`CONTINUATION_TESTS` inventory in `tools/verify.py`, reconcile its maintenance
bindings and run the required receiving profile on the composed tree. Full
receiving profiles have not been claimed here. Record CCI and GoTrack as
acquired
but held; metadata-only candidates remain discovery leads. Do not overwrite
other tracks' source-register or verification work.

Accept this source-qualification slice only after review. Retain the empirical
blocks until independently acquired, eligible observations support a justified
fit and a frozen, genuinely disjoint validation. Archive TRACK-13 only after
that scientific acceptance.
