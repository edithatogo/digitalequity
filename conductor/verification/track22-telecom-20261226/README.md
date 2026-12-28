# Radio documentation and quarterly tile registration

Track 22 PR 1, 26 December 2026 UTC. Register the version identities of
the two Speedtest by Ookla objects in the non-commercial partition. The
radio check establishes the ACMA documents only. The [registration](./registration.json)
records exact inputs, permissions, outcomes and three independent
workflow archives. No raw data or measurements are attached.

## Speedtest by Ookla

Two manual checks of [the first quarter of 2025](../../../docs/ookla-quarter.md)
on the same main revision used the official public bucket. The first
[run](https://github.com/edithatogo/digitalequity/actions/runs/51960130638/job/160651278873)
finished before the [second](https://github.com/edithatogo/digitalequity/actions/runs/51960899392/job/160653693927)
started. Their receipts agree on every field except the run ID.

- **Mobile**
  - **Observation** — The pinned version, 186,490,624 bytes and digest matched
    the [prior release](../track-01/source-availability.json).
  - **Permitted interpretation** — The earlier eleven-tile check remains
    confined to Brinsmead SA2. No new local coverage is established.
- **Fixed**
  - **Observation** — The current and pinned requests returned the same version,
    350,077,086 bytes and digest in both runs. The digest differs from mobile.
  - **Permitted interpretation** — Register the version only. Fixed schema,
    contents, Australian support and analytical suitability are unchecked.

The publisher README matched the earlier pinned digest. The current
legal text contained the licence name. A name check does not establish
equivalence to the historical terms bundle. Keep the combined source
and terms flags false. See the [licence gate](../../../docs/platinum-readiness-checklist.md)
and [partition mapping](../../../frontier/australian_atlas.py).
Keep the native tile and quarter identities. The checks discarded the
global objects without reading observations. No data entered an unrestricted
layer. Preserve credit, identify changes, respect non-commercial use and
share-alike, and imply no endorsement. No release, redistribution, CARE
decision or analysis is authorised. A separate review would be needed for
any Australian measurements. Never use these checks as evidence of 3G
reliance, shutdown timing, operator identity or individual service.

## ACMA

The [document run](https://github.com/edithatogo/digitalequity/actions/runs/51962135859/job/160657568104)
matched the exact RRL licence and Spectra format workbook in the
[Track 00 record](../track-00-source-availability.json). The bespoke terms
continue to apply. Based on Australian Communications and Media Authority
information. The [intake](../../../docs/archive-packet-checks.md#track-00-checks)
requested neither the technical ZIP nor client information. The earlier
technical evidence is still limited to one site and two transmitter records.
It cannot establish service dates, decommissioning, coverage or exposure.
The historical series remains outstanding.

## Verification and withdrawal

Each evidence entry binds the main commit, first manual attempt, job,
GitHub artifact digest and exact receipt digest. The artifact hash covers
the ZIP, the receipt hash covers its sole JSON member. Rebuild each Ookla
receipt by inserting `run_id` as the decimal string of that entry's
`run.id` into `common_receipt_without_run_id`. The ACMA receipt is
already complete. Encode each receipt using Python
`json.dumps(receipt, sort_keys=True, indent=2)` plus a final newline in
UTF-8. Compare its SHA-256 before reading the decision. Check the
[dispatch contract tests](../../../tests/test_workflow_contracts.py) with
`make verify VERIFY_PROFILES=contracts`. For any disagreement, withdraw
the affected registration in a new decision and retain these attempts.
No download, licence or promotion gate changes with this record.
