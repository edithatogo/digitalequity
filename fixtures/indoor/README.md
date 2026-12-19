# Synthetic indoor contract fixture

`minimal.json` contains nine tables and 25 rows. It composes shared
source/run/area/population/coverage tables with three owned building records,
two terrain-asset manifests and six indoor result rows. Every source is
synthetic; the run explicitly claims no analytical execution. Original shared
fixture source bytes and the three tiny owned source files have real SHA256
receipts. No public source snapshot or real indoor observation is included.

The two geography vintages retain the same string code `00123`; keys must not
coerce it to an integer or omit the vintage. The 100-person source count is
separate from an unknown count in the second vintage. Both explicitly named
synthetic wholesale footprints share one host, but their exact scope identities
differ. A third scope has no named members and is explicitly not assessed.

Case — Independent expected result

- **Weights 60/40; reference probabilities 0.8/0.2** — Weighted numerator 56;
  score 56 among 100 evaluated; none unevaluated
- **Second probability unavailable** — Weighted numerator 48; score 80 among 60
  evaluated; 40 unevaluated; 100 eligible
- **Stipulated entry-loss scenario** — 20–30 dB; score null/not applicable; no
  named network
- **Ordinal input with incomplete support** — No numeric attenuation or score;
  explicit susceptibility label and missing support
- **Insufficient model inputs** — `not_estimable`, 100 eligible/0 evaluated/100
  unevaluated, null score
- **Unknown native population** — Full support counts null/unknown; no invented
  zero or score

These are authored contract examples, not fitted model results. The two
calibration-shaped rows have `evidence_class=synthetic_arithmetic_reference`,
typed receipts and synthetic source closure. Their passing arithmetic does not
validate indoor service performance.

`buildings.jsonl` preserves original heights 12, -1 and null. Canonical heights
are 12, null and null. The first two records deliberately share identical
geometry and one duplicate group; their original line identities remain
distinct. Materials and residential probability are unknown. The last source
confidence is an observed zero with a declared non-height-accuracy scale.

`terrain-nodata.asc` is a tiny authored grid containing zero, negative
elevation and an explicit -9999 nodata marker. `terrain-undeclared.asc` has no
nodata declaration. Both manifests leave vertical CRS and native height unit
unknown. Their coordinates and source CRS are declared fixture metadata, not an
independently qualified raster-import operation.

`expectations.json` also records arithmetic -90 dBm minus 20 dB = -110 dBm and
minus 30 dB = -120 dBm. The test is algebra only: the owned result table does
not turn an ordinal outdoor tier into a received-power measurement or a
clinical-performance probability.

Run the independent oracle with
`.venv/bin/python tests/test_indoor_contracts.py`. After the parent’s
Rust/native gate, use
`dhe --offline contracts validate --fixture indoor-small`. Contract checks are
separate from model execution, geometry-engine qualification and public data
admission.

The typed-hash vectors are frozen independent preimages and hashes, including
exponent notation, negative zero, integer/float distinction and non-ASCII text.
They do not depend on JSON serializer exponent spelling.
