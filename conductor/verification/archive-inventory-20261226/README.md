# Public archive inventory, 26 December 2026

The [machine-readable source register](../../sources.json) has **150 unique
references**. The [earlier count of 130](https://github.com/edithatogo/digitalequity/blob/db4fb8547dce83e033433ede532fad63f35903f0/conductor/sources.json)
matches its first 130 IDs in order. The next 18 cover public evidence
reviews and the last two cover measurements held from calibration. Preserve
the [original narrative](../../sources.md) and its historical counts.
A reference can describe several releases, a method, a policy or software.

The [inventory](./coverage.json) reconciles the pinned register, both
[initial](../../protocols/hf-raw-archive-intake-20261223.json) and
[second](../../protocols/hf-raw-archive-intake-tranche2-20261223.json)
intake packets and [hosted checks](../public-replay-20261226/README.md).
Each reference has one disposition for public preservation. The evidence
covers these editions only. It cannot establish what other archives contain.

- **Original read back**
  - **References** — 0
  - **What the evidence supports** — No reviewed original has a complete public
    transfer and readback receipt here.
- **Published derivative**
  - **References** — 4
  - **What the evidence supports** — A verified release contains a derived
    product. Its original needs separate review.
- **Restricted**
  - **References** — 49
  - **What the evidence supports** — Access, licence conditions, third-party
    rights or research governance need separate handling.
- **Metadata only**
  - **References** — 29
  - **What the evidence supports** — Only a reference, catalogue or supporting
    material counts toward public preservation.
- **Missing readback**
  - **References** — 37
  - **What the evidence supports** — A release, sample or local preparation
    still lacks a verified public copy.
- **Inapplicable**
  - **References** — 31
  - **What the evidence supports** — Supporting method, standard, policy,
    schema, software or terms reference.

Set aside supporting references first. Then use the first applicable
class above. Restricted includes non-commercial and share-alike conditions,
local-only evidence and conditional derivatives. The two curated hospital
mappings preserve the underlying alias and no-derivatives conditions.
BITRE speeds retain separate OpenStreetMap ODbL terms. The optional
Geofabrik extract remains unacquired and retains the ODbL condition.
The MBS item file
has conflicting openness metadata and restricted linked schedules.
It cannot substitute for the telehealth extract. The two audit references
share the same conditional CSV. The general ADII and PHIDU geography
references retain their own non-commercial conditions.

Neither metadata nor missing readback grants rights. Some of these
references require a per-resource terms check before selecting a file.
Existing technical reviews and their limits on location, survey frame and
timing stand independently.

## Three public releases

The [original inventory](../continuation-20261218/sources/track07-public-releases.json)
and [reproduction record](../public-replay-20261226/reproduction.json)
agree on 29 ABS files and eight ADII files, including supporting material.
The ABS repository holds 2021 crosswalks, population and SA3 SEIFA
products under CC BY 4.0 with product exceptions. The ADII dashboard
release holds 2024 LGA products under CC BY-NC-SA 4.0. Preserve
[the credited editions and limitations](../../../docs/track-07-digital-inclusion.md).
The mobile release records supporting evidence. Only the pinned rights
receipt was confirmed in the hosted recovery attempts. No restricted
archive was accessed for this review.

## Original objects and recovery priorities

Each `original_objects` entry gives the register ID, packet status,
byte count and SHA-256. The packets retain URLs, editions, outstanding
conditions, and credits and terms evidence where recorded. Missing
attribution and rights evidence must be resolved before transfer. The
12 separate supporting objects use the packet's IDs and digests.
Neither packet records a successful transfer.

1. Restore the two original AIHW health ZIPs and their terms, then verify
   the ABS SA3 workbook and applicable terms. Both AIHW archives and both
   terms requests returned 403. The two December 26 ABS runs returned 503.
   Verify the workbook and terms independently on recovery.
2. Recover the exact September mobile CSV after two timeouts. Keep the
   edition and destination conditional. Even a successful recovery leaves
   redistribution on hold until publisher-specific permission is verified.
   For the three boundary archives and counts workbook, check embedded
   exceptions and source-specific redistribution terms before transfer.
3. Check both MBSP editions, both PHIDU releases and the AIHW mortality
   workbook against their packet identities, licences and destinations.
   These five and the first eight account for all 13 pending originals.
4. Keep four objects held. The ADII 2025 report text and data grant
   excludes logos. The two FNQROC objects and the Optus preview have
   unresolved rights. The temporary report replay leaves the whole PDF
   hold intact.

The 14 [batch families](../../../docs/track16-batch.md) have separate
mapping requirements in `batch_mapping_required`. A family name, nearby
reference or synthetic success cannot establish a source edition, its
rights, a compatible format or release eligibility. Each real batch needs
independent source verification in GitHub Actions before analysis. Preserve
native geography, time support, suppressed cells and CARE holds. Keep
causal estimates unavailable.

## Verification and update

Run `make verify VERIFY_PROFILES=continuation` from the repository root.
For the focused check, verify the local interpreter and run the same suite
as the intake workflow.

```sh
test "$(.venv/bin/python --version)" = "Python 3.15.1" &&
  .venv/bin/python -I -B -m unittest discover -s tests -p 'test_source_readiness.py'
```

It checks the 150-ID partition, historical prefix, eight evidence hashes,
all 17 original identities, 12 supporting objects, three public revisions,
five failed checks and 14 required adapter mappings without fetching data.
Keep every failed receipt. If evidence changes, add a dated successor and
reconcile its differences. Revert this inventory, index link and checks
together to withdraw this decision. No original bytes, transfer, analytical
admission or publication are part of this review.
