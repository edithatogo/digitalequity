# Track03 source admission

These notes describe the preserved source snapshots and admission decisions. They contain metadata only. Original records, pages, terms snapshots and acquisition evidence remain outside Git. Relative preservation paths identify the separate evidence collection, not files expected in the repository. Accepted implementation and analytical run receipts remain separate.

## Queensland reported crashes

The [official Road crash locations resource](https://www.data.qld.gov.au/dataset/crash-data-from-queensland-roads/resource/e88943c0-5968-4972-a15f-38e120d72ec0) was acquired as original CKAN JSON using `Crash_Year=2025` and `Loc_Local_Government_Area=Cairns Region`. One nonempty page contains 435 records; the exact total and an empty terminal page reconcile. The LGA selection avoids a coordinate-bbox filter that would silently remove missing-coordinate rows. The acquired cohort happens to contain no missing coordinates; unknown-LGA records cannot be assigned to Cairns by this filter.

There are 52 publisher fields plus CKAN `_id` (53 wire fields). `Crash_Ref_Number` is the exact text identity within the release. The 435 IDs occupy 408 distinct coordinate pairs, so co-located crashes must remain distinct. Declared coordinates are GDA2020/EPSG:7844, with unknown positional accuracy. Source administrative names do not supply a geographic code/version.

The data supplies year, month, weekday and hour, with no day of month, incident timestamp or source timezone. Canonical month intervals use a declared UTC boundary-encoding convention; they do not assert incident times. The resource ends 31 December 2025 inclusive. Separately, the publisher's full-characteristics cutoffs are 30 June 2026 inclusive for fatal and 31 January 2026 inclusive for nonfatal crashes. The complete 2025 selection lies within those reporting windows, while source revision status remains explicit: cutoff compliance is not finalisation.

The cohort has 5 fatal, 256 hospitalisation, 117 medical-treatment and 57 minor-injury crashes; the source counts 5 fatalities, 301 hospitalised casualties and 557 total casualties. Fatalities follow the source's 30-day definition. Hospitalised casualties means people sent to hospital, not independently verified admission or a harmonised serious-injury definition. Observed zeros remain zeros. No authoritative `-9` sentinel interpretation was established. Property-damage-only reporting ends after 2010. No traffic-exposure denominator, causal road-risk estimate, emergency-call success or ambulance response time is supplied.

The resource-specific licence is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Preserve Queensland/TMR attribution, release identity, changes and no-endorsement terms. Source-only acquisition, dictionary, rights and completeness qualification passed 29 checks; that count is separate from native importer acceptance.

## Cairns Hospital emergency-service documentation

The [official Cairns Hospital page](https://www.cairns-hinterland.health.qld.gov.au/hospitals-and-health-centres/cairns-hospital) documents an emergency department and published 24-hour opening statement. The [regional emergency page](https://www.cairns-hinterland.health.qld.gov.au/patients-and-visitors/going-to-hospital/emergency-department) corroborates the identity. The primary document was modified on 4 November 2026 and captured on 15 December 2026. It does not establish service validity throughout 2025, live staffing, trauma capability, emergency-call success or response time.

The prepared local capability mapping binds `AIHW_MYHOSPITALS:H0494` to exact facility version `care_v1_b9707d0be5a4ca3c643950c0f966d28235e20bebaf32f0e053accd8f66250a3c` and location identity `QSPATIAL:111001000002061`. Identity follows the already qualified exact name/address join. The inherited point is a modelled point on hospital grounds, not an emergency entrance. Operational readiness and entrance verification remain unknown. Document dates are not clinical verification dates. Any join to 2025 crash burden must explicitly declare the 2026 documentation vintage.

Queensland Health's [copyright statement](https://www.health.qld.gov.au/global/copyright-statement) applies [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) with retained exceptions. Redistribution remains conditional; do not relabel this source as CC BY 4.0. The local factual mapping is a prepared derivative and grants no broader rights. Source qualification passed 14 checks. A service-specific request returned 403 and was not admitted; no restricted access was attempted.

## Acquisition count and preservation

Count one analytical crash response and two admitted official capability documents. The three supporting copyright/disclaimer/licence documents, crash metadata/dictionary/count/terminal responses and terms snapshots are provenance objects. The capability mapping is one separately counted prepared derivative. The failed request is not an acquired data object.

| Preserved artifact | SHA256 |
|---|---|
| `track03-sources/qld-crashes/cairns-2025-page-000.json` | `d4b608c1bd0069dd7c21c98682e9571c4778f3e8a62c709d9fbd37f1766f8303` |
| `track03-sources/qld-crashes/cairns-2025-page-001-terminal.json` | `61183887153cfaf051bb2825fc2799a96059bc2ac819d50efaf76d65767b28ab` |
| `track03-sources/qld-crashes/source-receipt.json` | `3f7354547e3e314fe1a5948b86a3a85079fb6a8924b350574d99008046e13293` |
| `track03-sources/qld-crashes/terms-snapshot.json` | `b5489d78dac0cca65024a25c6957fcc9c0301c10efbc06f1dd5e7d7a47236755` |
| `track03-sources/qld-crashes/native-data-dictionary.json` | `4f9a008e524f9daa70b5ffd3b8c21fa3bf600c85dd903b97f89c00ebab2d8385` |
| `track03-sources/qld-crashes/native-response.schema.json` | `fbe8dc4c1a0d1836a4230bd576c5fcc20aba51d7ba4d2b41b127609fe7af6b63` |
| `track03-sources/qld-crashes/temporal-and-completeness.json` | `f411c38cf7d4ea6f43ffcf803f4b3ed82a7c7683dd258fc06162f8a306658d0c` |
| `track03-sources/qld-crashes/qualification.json` | `15c42c45d6ee762f5f439d0ac36c35d9f3bdfa06dcf0980664d15f9d23aefe2f` |
| `track03-sources/qld-crashes/adapter-handoff.json` | `7a809cc8704698b36c79a5df2670664d11211dbb215584851b0a08833e61ae46` |
| `track03-sources/cairns-emergency-capability/cairns-hospital.html` | `9f096943befb132eac9a40d1b7282ed9e0e828843362dac9f922762d80220ea0` |
| `track03-sources/cairns-emergency-capability/emergency-department.html` | `900758d6459c4c4ec689e5a34144ada34413ede24cbefb5e49e7a17455b554fa` |
| `track03-sources/cairns-emergency-capability/source-receipt.json` | `b389192a82920ed9747201fc58a95433bc03d81a8a59c15df38d5735dacd4579` |
| `track03-sources/cairns-emergency-capability/capability-review.json` | `5c70d094e07a9a78fd3e5005160bc6c8f2f7595679608be06c60bd946f78deb5` |
| `track03-sources/cairns-emergency-capability/capability-source-receipt.json` | `6cc4541732def266ea654b7a7bf769bd57c9f0e65b5acd1b7d44ecb78ad955c5` |
| `track03-sources/cairns-emergency-capability/terms-and-evidence-snapshot.json` | `48ea1f5d192ddbca34c58e6aa9f384ecaff1128b56d9199bc1adacae51cafb96` |
| `track03-sources/cairns-emergency-capability/qualification.json` | `6edc26a75dbdd097b8103d4f6e5039d425e7bdf4ba5ee85c5c5e265da4ec6ebf` |
| `track03-sources/cairns-emergency-capability/adapter-handoff.json` | `d3b7eebe4aa5170a352f7728b26633b61cdc554074773a27674e585281d93f76` |
