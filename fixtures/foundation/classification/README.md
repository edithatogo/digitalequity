# PR5 contextual classifications and lawful receipts

Run the complete synthetic native chain with:

```sh
.venv/bin/python tests/qualify_pr3_5.py --through-pr 5 \
  --output /absolute/new/qualification-directory
```

`dhe --offline import classification --job <job.json> --output <new-directory>`
has two bounded input paths. Both use a local `classification` asset and a
source-specific, eligible receipt with archived terms. A blocked or metadata-only
receipt cannot enter the analytical run.

**`dataset: mmm2023`** reads a saved official ArcGIS layer 2 feature response.
`SA1_CODE21`, `MMM_CODE23` and `MMM_NAME23` are mapped explicitly. The native
support is `SA1:ASGS2021`, while the classification version is `MMM2023`.
Requested codes must all occur once, classes must be 1–7, and a truncated response
fails. Conflicting duplicate assignments need separately evidenced fractions;
they are not silently converted into one category.

**`dataset: canonical`** accepts a JSON array of full canonical `classification`
or `covariate` rows. Common source/run metadata is supplied by the runner. The
declared `native_area_type` and `geography_version` must exactly match
`receipt.native_geography` in `type:version` form. Every row must retain that
support. A native survey estimate therefore cannot be relabelled as SA1 by
changing a job parameter. Covariates must also retain the native support string.
Known classification fractions conserve support; any uncovered classification
requires an explicit unknown class. MMM class limits apply to this path too.

The fixture retains PHN and PHA fractions 0.4/0.6 independently, preserving their
nonnested meaning. The synthetic ADII-like estimate 65.5 remains at its declared
SA2 support, while an attempted SA1 output fails. These are synthetic interface
tests, not empirical PHN/PHA/ADII data or endorsements of an ADII geography.

`provider-availability.json` records the reviewed PHN, PHIDU/PHA and ADII source
descriptors. Their provider-specific importers are deferred as the approved plan
requires. A lawful local file can pass the native-support interface, but its
actual terms, noncommercial/share-alike conditions, vintage and redistribution
status remain in the source receipt and licence report. No optional provider
asset is represented as acquired merely because its metadata is public.

`public-source-descriptors.json` records the separately acquired, bounded
official MMM2023 response and archived item-licence hashes. The genuine sample
has 14 Brinsmead SA1s assigned class 2, “Regional centres”. This is a bounded
source/layout qualification, not a national MMM completeness check.
