# Track 06: Offline MBSP inventory verification

## Purpose and authority

Continue the user-authorised implementation, review, merge and pruning work of
16 December 2026. The accepted source extensions provide a nine-response,
258-record Queensland MBSP snapshot, but restored snapshots have no maintained
offline verification command. Current source-register summaries also lag that
accepted qualification. This is a bounded T06-F01 reproducibility follow-on.

## Required behaviour

1. Add a read-only CLI accepting an inventory directory and a required externally
   trusted SHA-256 for its qualification receipt. Match that identity before
   trusting receipt content. Report verification as JSON on stdout; invalid input
   fails with a useful diagnostic and nonzero status.
2. Validate the fixed v1 receipt shape and all nine original response identities:
   expected relative filenames, fixed official URLs, byte counts and SHA-256
   hashes. Reject missing/duplicate/extra response descriptors, path escapes,
   symlinked inputs, non-regular or oversized files, malformed or duplicate-key
   JSON and non-finite values. Parse and hash the same bytes.
3. Reuse the acquisition's bounded source qualification to recompute metadata,
   CRS, geometry, count, object-ID and funded-site membership agreement. Compare
   all derived receipt fields with type-sensitive equality; false scope flags
   must not be accepted as integer zero or inferred from a matching hash alone.
4. Preserve existing acquisition behaviour and receipt format. Verification
   performs no network requests, creates no acquisition, and changes no input
   bytes. It supplies neither commissioning dates nor analytical eligibility.
5. Reconcile current source-register entries and guides with accepted P1/P2
   receipts. Retain original five-site and Total PPH scopes explicitly as
   historical; keep all archived specifications and verification bytes intact.

## Acceptance

- Existing 15 acquisition tests continue to pass.
- Focused positive and refusal cases cover authentic snapshots, receipt/source
  tampering, coherently rehashed replacements against the original trust anchor,
  membership drift, path/symlink attacks, malformed JSON, altered scope fields,
  bounded regular-file reads and absence of network/input writes.
- The restored real 258-record snapshot verifies against receipt SHA-256
  `19784352f4263fa33d0a488cb214342771ceef825cb387095b2bb7d7660a29bc`;
  before/after hashes of all ten input files match.
- Independent review, applicable CI and exact-head receiving checks pass before
  merging. Record actual merge/check/pruning evidence separately from local
  qualification. Preserve the Conductor pin and existing historical receipts.

## Scope limits and compatibility

A trusted hash binds this run to previously accepted bytes; it does not prove
that an arbitrary newly authored receipt came from the publisher. The original
requests are not a transactional snapshot. Complete-network inventory,
untreated-control and operational-timing flags remain false. No new source,
Rust production change, estimator, native replay or causal result is claimed.
The public result remains `not_estimable`; T06-F01–F05 remain open.

Rollback removes this additive verifier and restores the earlier acquisition
implementation and current-register text. Existing snapshot bytes and the v1
receipt format remain usable; no prior qualified producer is rewritten.
