# Synthetic emergency-corridor reference

`minimal.json` is the strict synthetic bundle consumed by the composed contract
validator and the planned `--fixture emergency-corridor-small` interface.
`source.txt` is its project-authored CC0source/terms record. There is no real
crash, facility-capability, carrier or emergency-service evidence in this bundle.

| Parent | Length | Reception | Route | Crash burden |
| --- | ---: | --- | --- | --- |
| A | 2000m | One confirmed host, including two MVNO brand labels | 1200s | None |
| B | 3000m | Explicit negative evidence for all three required hosts | 2700s | One fatal crash, two deaths |
| C | 5000m | Two negative hosts and one unknown host | Unreachable, duration null | One hospitalisation-labelled crash, one person sent to hospital |

`expectations.json` fixes the independent numerical answers. Baseline total
length is10000m:2000covered,3000known uncovered,5000unknown. The known
uncovered/over30-minute intersection is3000m and over60-minute intersection0m.
A3900-second B sensitivity makes both3000m. Unreachable5000m is separate; no
finite duration is fabricated. B split into1000m+2000m keeps one crash and two
deaths. A separate MOCN scenario demonstrates two hosts but one documented RAN
group, without a physical resilience claim.

Crash IDs are textual `0007` and `0008`. February2025 timestamps encode the
whole calendar month; weekday/hour do not invent the incident day. Their
reporting-window status does not change the independent `may_be_revised` flag.
All source counts and geometric precision keep separate missingness/accuracy
semantics. The region's SA2code is conspicuously synthetic.

`analysis-geodesic.json` is an independently constructed GRS80native geodesic
fixture supplied for the later analysis qualification. Its2D WKB is reused in
the contract bundle; the contract's length facts remain declared synthetic
values. This does not claim that a production transformation, GeoParquet writer,
coverage overlay or router has executed.

Run the independent structural/arithmetic checks with:

```sh
python3 -m unittest tests.test_corridor_contracts
```

Rust semantic tests are in `src/corridor_contracts.rs`. Full shared-schema
validation and native runtime qualification are separately coordinated by the
root build/qualification process. There are no generated Parquet outputs in
this fixture directory.
