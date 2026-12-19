# Track 09 supply and workforce preparation gate

The previously accepted regional and national outcome extracts remain unchanged.
This is a bounded preparatory increment of TRACK-09-PR-3, not source admission
or native dhe qualification.

## Offline operation

Use tools/health_atlas_readiness.py with --offline, --dossier, --dossier-sha256
(the independently retained digest of the reviewed dossier), and --source-root
when a source lock is present.
The dossier is a JSON object with schema_version "1.0.0", candidate_id, family,
scope, gates, and optionally data_source_id and source_lock (the existing
source_readiness lock contract).
Gates have status missing, insufficient or passed, with evidence_ids
referencing separate verified review artifacts for passed gates.
Retain evidence and reviewed dossier externally; do not commit sensitive source
rows or holder identities.
Data and terms must be distinct; byte-identical aliases and duplicate review
IDs cannot supply positive evidence.
The gate reuses the established exact-byte source verifier. Dossier and input
bytes are assumed static throughout the offline invocation.
A successful CLI execution may report blocked; eligible_for_adapter_review is
permission to proceed to independent source-specific review, not permission to
admit data, publish, infer completeness or produce estimates.
The checker cannot judge the semantic correctness of a human review or qualify
original table/measure identities, suppression and native geography by itself.

## Source discovery and remaining blockers

See [candidate discovery](source-discovery.json). No candidate was promoted
from metadata-only discovery to analytical admission.
GP/pharmacy historical GA service retirement and government-only successor
access require an alternative permitted extract.
Queensland pharmacy register is a promising bounded source but licence
currency, duplicate premises, sector coverage, capability and reuse remain
separate.
Medicare UCC finder is programme-specific and not proof of all urgent-care services.
NHWDS and the separately defined GP primary-care workforce workbook need exact
release and rights evidence.
Prior PHC19 results do not establish modality-specific joint support. PHIDU
workbooks require their own terms, indicators, geography, denominators and
suppression.
Prefer the PHIDU Queensland workbook as the next noncommercial, geographically
native source if exact bytes can be obtained and terms confirmed.
None of these limitations invalidate already qualified regional or national
outcome results.

## Review and verification

See [focused verification receipt](qualification.json). Local focused tests ran
against a byte-identical existing helper; the full local suite was not
executable without a repository checkout.
Hosted checks and review are separate receiving evidence. No source-level or
full-track acceptance is claimed.
