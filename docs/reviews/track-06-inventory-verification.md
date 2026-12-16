# Review Report: Offline MBSP inventory verification

## Summary

The bounded verifier and source-register reconciliation pass review after two
corrections; local qualification is complete and receiving GitHub gates remain
separately evidenced.

## Verification Checks

- [x] **Plan Compliance:** Yes — external receipt hash, nine fixed responses,
      shared qualification, typed comparison and offline read-only behaviour.
- [x] **Style Compliance:** Pass — standard library, a shared pure qualifier,
      explicit diagnostics and no new dependency or adapter framework.
- [x] **New Tests:** Yes — 30 verifier tests, including two review regressions.
- [x] **Test Coverage:** Yes for the bounded contract — independent fixtures,
      coherent rehashing, malformed/non-finite JSON, strict types, safe file
      opening, no network/input writes and isolated CLI behaviour.
- [x] **Test Results:** Passed — 15 acquisition tests, 30 verifier tests, the
      restored 258-record snapshot and five independent altered-copy checks.

## Findings

### Medium — VFY-R01: descriptor leak on input replacement (fixed)

**File:** `tools/verify_mbsp_inventory.py`, `_read_regular`.

After `os.open` succeeded, `os.fdopen` could fail before its context manager
owned the descriptor. A regular-file-to-directory replacement correctly refused
verification but increased the open descriptor count from four to five. The fix
retains ownership with `closefd=False` and closes the descriptor in `finally`.
Independent directory, FIFO and symlink replacement checks now refuse without
leaks or blocking. Before/after regression evidence is retained.

### Medium — VFY-R02: object-valued attribution admitted (fixed)

**File:** `tools/verify_mbsp_inventory.py`, `verify_inventory`.

Matching object-valued source/receipt attribution passed semantic equality when
the caller supplied that candidate receipt's own digest. This was a fixed-schema
defect, not a bypass of the original trusted hash. The verifier now requires
`publisher_attribution` to be text or null before source requalification. The
before-fix case demonstrates acceptance and the final regression demonstrates
refusal. Valid acquisition receipt bytes are unchanged.

## Evidence and review scope

The [qualification receipt](../../conductor/verification/track-06-inventory-verification/qualification.json)
records source/test hashes, the trusted receipt, restored inputs and external
evidence identities. The [review receipt](../../conductor/verification/track-06-inventory-verification/review.json)
records independent review and resolved findings. Initial implementation is local
commit `6d3eeb7`; corrections are `87cd6f8`. Local history is retained in the final
evidence package; the receiving PR records the delivered GitHub tree.

All ten source files retain their before/after bytes. The current register agrees
with accepted P1/P2 category and inventory receipts; unrelated entries and
historical counters retain their scope. All 198 pre-existing archive/verification
files and the Conductor pin remain unchanged. No unresolved finding remains.

Verification does not authenticate an arbitrary new receipt. Source requests
remain non-transactional, and no new native spatial or analytical replay is
claimed. Public reports remain `not_estimable`, with 14 unknown exposures per
category and zero causal estimates. Broader T06-F01–F05 requirements remain open.

## Receiving decision

Proceed to exact-head GitHub checks and an expected-head merge. Actual receiving
checks, review state, merged-main checks and pruning are recorded in the separate
delivery artifact. This review does not predeclare those later actions successful.
