# Speedtest by Ookla quarter registration

Track 22 PR 1 uses the existing [source intake](../.github/workflows/publish-hf.yml)
for a bounded, read-only comparison. It covers the first quarter of 2025
from 1 January inclusive to 1 April exclusive. All downstream use remains
limited to Australia. Both objects are global publisher files. Hash their
bytes in transit, discard them and do not decode rows. No tile coordinate,
measurement, table or derived record enters Git or the retained artifact.

## Distinct editions

- **Mobile.** The [Track 01 receipt](../conductor/verification/track-01/source-availability.json)
  identifies the exact version, 186,490,624 bytes and SHA-256. Check all
  three against the versioned public response. The [earlier work](connectivity-runtime.md)
  qualifies only eleven native tiles intersecting Brinsmead SA2. No carrier,
  generation, causal exposure, service availability or individual speed
  follows from a quarterly mean.
- **Fixed.** Use the same publisher and quarter with the fixed object key
  under the [published naming convention](https://github.com/teamookla/ookla-open-data/blob/71a1575a5bd5d9d805307ba01d43fe032098c102/README.md).
  Record the public S3 version identifier. Fetch that immutable version
  and require an equal checksum, length and version. Reject fixed bytes
  identical to the known mobile file regardless of version. The mobile schema,
  release and geographical qualification do not apply to the fixed layer.

## Rights and safety

The [reader](../tools/verify_ookla_quarter.py) first checks the exact
publisher declaration against the Track 01 documentation digest and
records the bytes and digest of the current [legal code](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en).
The reader looks for the licence name in the text. This check cannot
verify full legal equivalence. Neither check
replaces the historical terms bundle. Keep `terms_exact` and
`source_exact` false for the combined intake. Preserve the historical
licence for Speedtest by Ookla Global Fixed and Mobile Network Performance
Maps. Keep attribution, changes, non-commercial use, share-alike conditions
and no endorsement with the source.

Both observations stay in the `non_commercial_share_alike` partition under
[the first Platinum gate](platinum-readiness-checklist.md). No commercial
use, unconditional redistribution, Hub upload, scientific admission, CARE
approval or public promotion follows. A future release would require a
separate source and rights decision. No fixed observation may enter the
mobile importer or a shutdown study through this check.

## Verification and withdrawal

Run `make verify VERIFY_PROFILES=contracts` for the offline tests. They
cover a synthetic success and eighteen failures including changed terms,
the same file in both roles with matching or distinct versions, altered
and truncated objects, missing versions, timeout and a refused request. Public
access is confined to a manual dispatch of the existing
preflight on main. Choose `ookla-2025q1`. The job has read-only contents
permission and no credential for publication. No user URL, redirect,
account or paid endpoint is accepted.

A successful observation requires complete HTTP 200 responses, a 1 MiB
document limit, a 1 GiB object limit, matching declared sizes when present
and both Parquet markers. A failed attempt leaves a partial or failed
receipt. The successful result is `candidate_versions_observed_review_required`.
Compare every version and digest across two independent dispatches at the
same revision before recording a candidate. Keep conflicting attempts.
The immutable source and terms archive, analytical admission and review
of native support remain separate. Revert the choice, helper, tests and
live inventory together to withdraw this intake.
