# Implementation plan: Offline MBSP inventory verification

## Slice TRACK-06-INVENTORY-VERIFY-PR-1

**Owner:** root coordinator, with delegated implementation and independent review.
**Prerequisites:** TRACK-06-SOURCES-PR-1 and TRACK-06-SOURCES-PR-2 (PRs #32 and #33).
**Base:** `db0b81d387ce53e725826d767018344887315c68`.
**Inputs:** existing v1 qualification and nine original response files; trusted
qualification SHA-256 supplied separately. **Output:** JSON verification result.
**Compatibility:** existing acquisition format and historical receipts preserved.
Commit references below identify local implementation history. Receiving GitHub
identities and checks are recorded separately at the delivery gate.

### Phase 1: Contract and implementation

- [x] Write meaningful failing verifier cases and retain the initial failure.
      All 28 initial cases fail before the verifier exists; the external
      `verifier-red.json` records the command and test hash.
- [x] Extract the shared pure qualifier and implement the bounded read-only
      verifier, preserving acquisition behaviour (`6d3eeb7`).
- [x] Run acquisition/verifier suites and add the verifier to contract CI.
      Final result: 15 existing acquisition tests and 30 verifier tests pass.
- [x] Phase verification: inspect code and evidence against the specification.
      The [qualification receipt](../../verification/track-06-inventory-verification/qualification.json)
      records final source hashes, commands, inputs and executed results.

### Phase 2: Real snapshot and current-register reconciliation

- [x] Recover the saved archive at SHA-256
      `b021ed2bc59af5f31326f1d6f7c73e62ec7b6fbc59d68df8a6887de908154916`
      and extract the ten independently identified MBSP files. The final isolated
      CLI verifies the trusted receipt and all 258 records.
- [x] Preserve all ten original input hashes and directory members before/after.
      Five independent altered-copy cases refuse changed bytes, coherent rehashing
      against the original anchor, rehashed count drift, an integer scope flag,
      and a source symlink. Failed runs also preserve their inputs.
- [x] Reconcile current source-register JSON/Markdown and guides while preserving
      historical scopes and scientific limits (`0426dad`).
- [x] Phase verification: all 18 register comparisons, 33 local Markdown links and
      independent register review pass. Unrelated source entries are unchanged.
      This restores accepted evidence; it adds no acquisition or native replay.

### Phase 3: Review and local archive

- [x] Conduct independent review, apply both findings and verify corrections.
      See the [review report](../../../docs/reviews/track-06-inventory-verification.md)
      and [review receipt](../../verification/track-06-inventory-verification/review.json).
- [x] Reconcile plan, metadata, DAG and registry; archive this bounded track.
- [x] Preserve all 198 baseline archive/verification files and Conductor pin
      `6e8f9a860bcdd6a2c423473c12e745200688c633`.
- [x] Phase verification: distinguish qualified local implementation/review from
      receiving delivery. Original T06-F01–F05 remain open; the public result is
      still `not_estimable`.

### Review fixes

- [x] VFY-R01: Close an input descriptor even if file-object adoption fails
      (`87cd6f8`). The original file-to-directory race leaked one descriptor;
      corrected directory/FIFO/symlink races refuse with stable descriptor counts.
- [x] VFY-R02: Enforce string-or-null publisher attribution (`87cd6f8`). A matching
      object-valued source/receipt previously passed with its own candidate hash;
      the corrected schema check refuses it. This was not a bypass of the
      original external trust anchor. All 45 tests and real-source cases pass.

## Receiving and cleanup gate

The user authorised publication, review fixes, conflict resolution, merging and
pruning. Final delivery must inspect exact receiving-head CI, comments and
mergeability, merge with an expected-head lease, verify merged-main checks, and
prune the merged branch. The receiving PR and separate final delivery artifact
record these actual outcomes. This local archive does not invent a future merge
hash or present local tests as receiving CI. The evidence package preserves the
local commit history and the reviewed before/after cases.
