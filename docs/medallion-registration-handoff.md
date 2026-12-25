# Materialised dataset registration — Track 21 to Track 15

Status: **candidate registration handoff, not a sealed medallion snapshot**.
The existing Track 15 PR-6 medallion integrator owns the canonical catalogue
and its embedded adapters; the source-intake incumbent retains acquisition
and archive ownership. No reserved file is edited in this increment.

The [handoff](../conductor/verification/track-21-20261223/medallion-registration-handoff.json)
binds the observed public Track 07 immutable release inventories and four
historically executed health/regional runs to exact file identities.

| Materialised family | Evidence | Disposition |
| --- | --- | --- |
| ABS geography and SEIFA public release | 29 pinned files | 18 candidate Silver data files, one reconciliation CSV and ten supporting files; retained-public-release adapter needed |
| ADII 2024 provider-area release | 8 pinned files | Two candidate Silver data files and six supporting files; separate non-commercial/share-alike rights; no SA3 allocation |
| FNQ/national health and regional-equity runs | Four historical receipts; 24 output files | Existing Python adapters support four Silver, 16 Gold descriptive/report and four supporting outputs; exact complete files and source closure must be materialised |
| Mobile audit guide | Metadata-only current public edition | No analytical Bronze/Silver admission; historical five-file check refers to a different revision |
| Track 16 batch | PR #135 | No successful physical materialisation receipt observed; do not register expected outputs |
| Other external native/Python run inventories | Not accessible from Git receipts alone | Enumerate actual retained manifests and assets through the existing owner |

These are file references, not counts of distinct scientific datasets.
The two public releases include duplicate byte identities across paths;
two SEIFA files also occur in the historical regional run outputs. Preserve
each source/producer identity without treating duplicates as independent
evidence. Do not delete or rewrite historical receipts.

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

1. **Track 07 public releases:** reuse `tools/track07_release.py` and its
   exact release/producer/manifest/crosswalk checks to qualify the
   retained files. The medallion owner adds a fixed retained-public-release
   adapter (including a verified source and producer closure), not generic
   arbitrary files or raw Bronze entries for published derivatives.
   Preserve candidate-layer mappings, special-purpose geography and
   non-commercial ADII terms; do not conflate release metadata and data.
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
4. Register the focused synthetic test
   `tests/test_prepare_medallion_registration.py` in the existing
   approved Actions harness. Obtain agent-panel and receiving evidence.
   No shared workflow, catalogue implementation, historical receipt or
   review/protection gate is modified by this handoff.

The separate source-intake and shared workflow owners remain responsible
for their reserved paths. No acquisition, real analytical replay, dataset
upload, or native catalogue seal is claimed by this candidate.
