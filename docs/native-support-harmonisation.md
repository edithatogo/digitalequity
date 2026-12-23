# Track 21 — native geography and support harmonisation

This increment consumes the existing Track 07 public release, not new
source acquisitions. It is stacked on the qualified synthetic Silver
candidate (#135). The existing native Rust crosswalk/area-overlay
implementation remains authoritative for polygon and cross-vintage
operations; no duplicate spatial engine is introduced.

## Capability

- Verify both complete public ABS and ADII derivative releases against the
  independently retained Track 07 release inventory and its existing
  producer/manifest/crosswalk verifier. Keep ADII's provider geography and
  separate licence; do not infer ASGS2021 LGA support.
- Build exact publisher-native MB, SA1, SA2 and SA3 parent and population
  indices from the materialised crosswalk. Reject duplicate blocks,
  conflicting parent relations and invalid native codes. Special-purpose
  residents and the Outside Australia record are not assigned to polygons.
- Verify population conservation and the published SA3 totals, and verify
  that the FNQ index is the matching national subset.
- Expose an exact native support key (area type, code, vintage, period type,
  precision and period label). Only explicitly supported native date,
  month, quarter, calendar-year and financial-year labels are accepted.
  Unknown, different or unsupported support must remain separate.
- Roll up only observed 2021 usual-resident Census counts from complete
  finer native partitions. A missing, estimated or withheld cell is never
  replaced from the population index; no partial subtotal is emitted.
  Source/period/vintage/denominator changes require separate qualification.

The population values are published perturbed 2021 Census counts, not
current ERP. Matching support keys establish co-location in the same
declared time support, not clinical comparability, a valid causal
design, population-weighted interpolation or an equivalence of measures.
Measure-specific units, definitions, denominator concepts, residence
versus provider basis and rights remain separate. No ADII SA3 allocation,
cross-vintage weighting, new study result or native runtime acceptance.

## Actions execution

The existing Track 21 Silver qualification workflow runs the synthetic
known-answer tests and stages only the existing pinned public derivative
releases into runner-temporary directories. The established Track 07
verifier checks bytes, release identity, producer receipts and partition
reassembly. The new consumer verifies the native indices and writes an
aggregate readback receipt. No raw or derived row-level tables are
uploaded. This is read-only consumption of already published material,
not the source-intake agent's archive acquisition/transfer scope.

The existing focused synthetic command is:

```sh
python -I -B tests/test_native_support.py -v
```

The real readback requires the Actions execution context and staged
snapshots, never a mutable source URL or a rehashed untrusted pin:

```sh
python -I -B tools/native_support.py --offline \
  --abs "$RUNNER_TEMP/track21-public-derivatives/abs" \
  --adii "$RUNNER_TEMP/track21-public-derivatives/adii" \
  --expected-release-sha256 3193eac9b786339dc5fd56d4a064292a7b92ae80052280882de58cb7a6602ef2
```

The readback is evidence for the existing medallion receiving owner and
the registration handoff (#137). It does not create a new catalogue
or admit derivative releases as original Bronze inputs. Retain the
actual workflow/run identity, exact checkout, logs and aggregate receipt.
A failed download, checksum or support comparison must remain a failure.

## Remaining horizontal work

Register the verified retained-release references through the existing
fixed medallion adapter, with the original source/terms/producer closure.
Then extend the shared temporal and measure compatibility contract to
explicitly versioned native datasets, including observation intervals,
units, numerator/denominator concepts and missingness; add reviewed
cross-vintage population or area correspondences where justified.
Do not infer a valid correspondence from equal labels or redistribute
suppressed observations. Retain all existing scientific, CARE and
publication holds and obtain agent-panel/receiving evidence before
acceptance.
