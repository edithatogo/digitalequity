# Materialised dataset registration — Track 21 to Track 15

Status: **candidate registration handoff, not a sealed medallion snapshot**.
The existing Track 15 PR-6 medallion integrator owns the canonical catalogue
and its embedded adapters; the source-intake incumbent retains acquisition
and archive ownership. The comparison below extends the existing reviewed workflow.

The [handoff](../conductor/verification/track-21-20261223/medallion-registration-handoff.json)
binds the observed public Track 07 immutable release inventories and four
historically executed health/regional runs to exact file identities.

| Materialised family | Evidence | Disposition |
| --- | --- | --- |
| ABS geography and SEIFA public release | 29 pinned files | 18 candidate Silver data files, one reconciliation CSV and ten supporting files; retained-public-release adapter needed |
| ADII 2024 provider-area release | 8 pinned files | Two candidate Silver data files and six supporting files; separate non-commercial/share-alike rights; no SA3 allocation |
| FNQ/national health and regional-equity runs | Four historical receipts; 24 output files | Existing Python adapters support four Silver, 16 Gold descriptive/report and four supporting outputs; exact complete files and source closure must be materialised |
| Mobile audit guide | Metadata-only current public edition | No analytical Bronze/Silver admission; historical five-file check refers to a different revision |
| Track 16 batch | [Qualification](../conductor/tracks/track_21_rust_runtime_and_real_data_execution_20261223/plan.md) | Synthetic checks passed. Actual public batch outputs still require source and format review. |
| Other external native/Python run inventories | Not accessible from Git receipts alone | Enumerate actual retained manifests and assets through the existing owner |

These are file references, not counts of distinct scientific datasets.
The two public releases include duplicate byte identities across paths;
two SEIFA files also occur in the historical regional run outputs. Preserve
each source/producer identity without treating duplicates as independent
evidence. Do not delete or rewrite historical receipts.

## Compare the two public releases

The trusted [Silver workflow](../.github/workflows/track21-silver-qualification.yml)
first runs the existing [public file checks](../tools/track07_release.py)
and [geographical support checks](native-support-harmonisation.md).
On a manual run of main it then compares only the aggregate readback
with the [two earlier successful runs](../conductor/verification/public-replay-20261226/README.md).
It adds no request to either data provider.

To repeat this comparison offline with a retained aggregate receipt,
run the following command in the approved 3.15.1 environment.

```bash
python -I -B tools/prepare_medallion_registration.py \
  --check-public-readback "$EVIDENCE/native-support-readback.json"
```

The comparison checks the packet, the public release inventory and
the pair of reviewed receipt digests. It verifies each path against
the fixed Track 07 file list and assigns a role independently. The
jurisdiction reconciliation table stays separate from the candidate
Silver files. The 37 paths represent 36 distinct digests. Among the
20 candidate paths there are 19 distinct digests. Keep both ABS paths
for the duplicated population table and preserve ADII's separate
non-commercial and share-alike conditions. Never allocate provider
areas to SA3 on the strength of this check.

A matching `registration-readback.json` means that the registration
plan agrees with the supplied aggregate. By itself the comparison
cannot prove a fresh download. Check the preceding job steps and exact
checkout to establish which run produced it. On a changed digest,
preserve the mismatch and review the new edition. Neither this
command nor the receipt admits a dataset to the catalogue. The full
source and producer chain, including archived licences, is still
required. To withdraw this comparison remove its manual step, tests,
bindings and command together. Keep the original releases, readbacks
and inventory preparation command intact.

## ADII 2024 provider areas

The `adii-provider-areas/1` adapter recognises only the
[2024 public release](../conductor/verification/continuation-20261218/sources/track07-public-releases.json).
The two `adii_lga.csv` files are candidate Silver derivatives under
CC BY-NC-SA 4.0. Six other files carry documentation, summaries and
receipts. None of the eight files may stand in for original inputs.
Retain attribution and the separate non-commercial and share-alike
conditions. The source terms exclude logos. Keep the local research,
redistribution, scientific and publication decisions separate.

Each call to `Files.document` or `pinned_summary` reads a single
snapshot of at most 8 MiB. These readers check the SHA-256 before
decoding those same bytes. They reject invalid UTF-8, duplicate keys
at any depth, non-finite numbers and non-object roots. The catalogue
reader rechecks file identities before returning. Track 07 independently
reads its producer receipts and checks the release manifest separately.

The [FNQ receipt](../conductor/verification/continuation-20261218/sources/track07-adii-fnq.json)
covers four supporting files and four Queensland responses.
The [national receipt](../conductor/verification/continuation-20261218/sources/track07-adii-national.json)
names its exact FNQ predecessor and all 36 original inputs. Both
require the same [source lock](../conductor/protocols/track07-adii-2024-lock.json)
and the same four historical producers from
[`896afcb`](https://github.com/edithatogo/digitalequity/tree/896afcb6140159d91999b5067e5b68a242a05ffa/tools).
Read the producers only as evidence. Do not execute them or substitute
the current checkout. Check the metadata offline without original data.

```bash
.venv/bin/python --version
.venv/bin/python -I -B -c 'import sys; sys.path.insert(0, "."); from tools.prepare_medallion_registration import retained_adii_references; print(retained_adii_references())'
```

The metadata check cannot verify retained originals. Before preparing
an inventory, recover every archived response and the original terms.
The [dashboard comparison](../conductor/verification/track22-adii-references-20261226/README.md) cannot supply those files.
On a trusted manual main runner only, keep the following directories
outside Git under a single external root. Use the exact release paths
and source-lock paths relative to their respective directories.

| Directory | Required inputs |
| --- | --- |
| `release/` | All eight published files at the reviewed revision |
| `sources/` | All 36 original files, including terms and support files |
| `producers/` | `adii_lga.py`, `source_readiness.py`, `acquire_mbsp_inventory.py` and `intervention_history.py` |

Use the existing 1.1.0 inventory and its approved interpreter. Supply
an unused output path beside that inventory. Keep the existing
inventory and relative paths intact.

```bash
python -I -B tools/prepare_medallion_registration.py \
  --prepare-adii "$RETAINED_ADII_ROOT" \
  --base-inventory "$BASE_INVENTORY" --base-sha256 "$BASE_SHA256" \
  --output "$NEW_INVENTORY"
```

This optional preparation checks the release with
[Track 07](../tools/track07_release.py), including the Git blobs and
manifest. The embedded verifier then checks every file and producer,
the lock, terms and two-scope lineage. It repeats those checks when
the existing snapshot and verify commands below read the inventory.
The entry is one combined reference to the two linked receipts.
The two published scopes overlap. Do not add them together, assign
provider areas to SA3 or treat the release as a qualified survey array.
The remaining ABS adapter is still pending, so the common preparation
receipt retains `public_release_adapter_pending`.

No live workflow is enabled by this option. A refusal leaves catalogue
admission pending. To withdraw, retain the previous inventory and
revert the adapter, preparation option, coverage, path filters and
current bindings together. Preserve the original publication records.

## Existing adapter registration

Use the original, reviewed source bytes and the producing output files,
not regenerated summaries or a substitute edition. The existing
`health-descriptive/1` and `regional-equity/1.0.0` adapters are
sufficient for the four historical runs. Preserve the exact prerequisite
graph: regional health before national health, each regional-equity run
depends on its matching health run, and national regional-equity also
depends on the FNQ regional-equity run.

The new `tools/prepare_medallion_registration.py` extends an existing
external medallion inventory 1.1.0 with those four run entries. It checks
the pinned registration packet and base inventory, resolves health
source roles against a separately approved health lock using exact
source/terms identity, and invokes the existing Python catalogue verifier
against all retained files and dependencies. Conflicting run identities
or aliases for a receipt fail. Existing native entries and the interpreter
pin are retained; no catalogue or input is overwritten.

The retained root supplied by the owner has the following layout
(relative paths are requirements, not claims that the files are present):

```text
retained/
  sources/health/       # original AIHW inputs and archived terms per health lock
  sources/regional/     # exact paths in continuation-20261218-source-lock.json
  health/fnq/           # six exact original output files
  health/national/
  description/fnq/
  description/national/
  producers/            # exact historical producer copies, including source_readiness.py
```

In the existing reviewed GitHub Actions environment, provision the
qualified binary and CPython 3.15.1, materialise the owner-approved
inputs outside the checkout, and supply independently retained pins.
Use an output in the same directory as the original inventory so existing
relative references remain valid.

```bash
python -I -B tools/prepare_medallion_registration.py \
  --base-inventory "$BASE_INVENTORY" --base-sha256 "$BASE_SHA256" \
  --packet-sha256 "$REVIEWED_PACKET_SHA256" \
  --retained-root "$RETAINED_ROOT" \
  --health-lock "$HEALTH_LOCK" --health-lock-sha256 "$HEALTH_LOCK_SHA256" \
  --output "$NEW_INVENTORY"
```

The original inventory must already be 1.1.0 with the approved interpreter.
If it is native-only 1.0.0, the existing medallion owner must first supply
the reviewed interpreter decision. Do not manufacture a health lock:
the source-intake owner must supply the exact archived terms and reviewed
rights, including their independently retained length and SHA-256.
The preparation result includes the new inventory digest. That is a
prepared inventory identity, not native acceptance.

Then invoke the existing canonical commands, using the prepared identity
from the preparation receipt and retaining the verified snapshot digest:

```bash
dhe --offline medallion snapshot \
  --inventory "$NEW_INVENTORY" --expected-sha256 "$PREPARED_INVENTORY_SHA256" \
  --output "$NEW_SNAPSHOT"
dhe --offline medallion verify \
  --input "$NEW_SNAPSHOT" --expected-sha256 "$RETAINED_SNAPSHOT_SHA256"
```

Do not expose real inventory paths or source/row-level artifacts in public
GitHub Actions artifacts. Retain only permitted bounded verification
receipts. A passed snapshot establishes catalogue verification, not
publication, native requalification of historical Python execution, or
scientific acceptance.

## Remaining adapter and receiving decisions

1. **Track 07 public releases** still require the complete ADII retained
   inputs and receiving decision described above. The ABS adapter must
   also verify the geography producers, SEIFA lineage, manifest, split
   crosswalk and special-purpose geography. Published derivatives do
   not replace Bronze sources.
2. **Track 16 Silver:** obtain a successful, exact-head physical Parquet
   qualification and then actual public-input batch materialisation.
   Bind each table to the batch pin, child source/terms manifests, row
   counts, schema, null counts, CARE partition and producing code.
   Add an explicit receipt adapter only after that contract is qualified.
3. **Other retained runs:** enumerate the original native inventory and
   producer-specific external manifests with the medallion owner, and
   apply the existing fixed adapters or a reviewed new adapter. Never
   infer payload availability from a receipt, synthetic fixture or
   planned source list.

The [existing verification harness](../tools/verify.py) now includes
`tests/test_prepare_medallion_registration.py` in its explicit profile.
It checks synthetic registration cases and retained metadata. It does
not execute the real inventory preparation command.

The separate source-intake and shared workflow owners remain responsible
for their reserved paths. No acquisition, real analytical replay, dataset
upload, or native catalogue seal is claimed by this candidate.
