# TRACK-25 — Plan

Status: **in_progress**. Prerequisites are accepted bounded receipts, not whole-track completion. Do not mark completed on specification alone.

## Slice 1 — `TRACK-25-PR-1`: Protocol and novelty/feasibility review

Prerequisites: `TRACK-10-PR-3`, `TRACK-14-PR-3`.

Candidate prepared 23 December and amended 26 December: [protocol](./study-01-protocol.md),
[targeted novelty screen](./study-01-novelty.md) and
[source-support manifest](./study-01-source-support.json).
The parent planning PR (#129) has landed. An initial three-agent review
requested changes. The amendment adds the PubMed/Crossref screen, exact
estimands, rejection tests and separate original/derivative evidence.
Acceptance requires review of the amended candidate and receiving CI.
The protocol does not certify analytical replay or publication.

- [~] Freeze descriptive protocol, review literature with search dates and inclusion rationale, map variables to exact source support and register candidate estimands; independent protocol review or explicit defer decision.
- [ ] Independently review exact source, outputs and acceptance evidence; retain negative findings and receiving CI.

## Slice 2 — `TRACK-25-PR-2`: Bounded reproducible analytical snapshot

Prerequisites: `TRACK-25-PR-1`.

Execution venue: GitHub Actions only, as directed by the owner. No real
analytical computation in chat, local assistant environments or another
compute service. Source acquisition and checksum checks are separate
from offline analysis within the Actions job.

Preparatory sub-slice: [public support replay](../../../.github/workflows/study01-support-replay.yml)
reuses the previously qualified join audit against four immutable public
derivative files. Retain only aggregate regression evidence, exact checked-out
commit and Actions run identity. This is not a raw health-data replay,
study-protocol acceptance, or release. The Track 15 workflow owner must
review admission; the full study still requires the agent-panel and
receiving gates. Do not infer new results from historical reference counts.

Full replay requires the exact admitted HPF76 and PHC19 archives and
terms snapshots, the locked ABS and ADII inputs, and approved source
intake/readback receipts. Preserve FNQ-before-national execution and
the separate source-rights and publication holds.

- [ ] Use admitted bounded receipts; regenerate FNQ then national analytical subset with hashes, missingness/suppression and geography checks, independent source-cell/denominator and sensitivity review. Record unavailable inputs; do not wait for optional new sources.
- [ ] Independently review exact source, outputs and acceptance evidence; retain negative findings and receiving CI.

## Slice 3 — `TRACK-25-PR-3`: First manuscript and atlas release package

Prerequisites: `TRACK-25-PR-2`.

- [ ] Produce tables, figures, draft manuscript, reproducibility appendix, source/rights and CARE checklist; independent scientific and disclosure review, no submission or publication.
- [ ] Independently review exact source, outputs and acceptance evidence; retain negative findings and receiving CI.

## Slice 4 — `TRACK-25-PR-4`: Double exclusion and conditional decision portfolio

Prerequisites: `TRACK-25-PR-1`, `TRACK-17-PR-2`.

- [ ] Prioritise compatible digital/physical support and conditional VOI; freeze separate protocols and feasibility receipts for remaining studies. Use existing method owners; empirical inference only after independent Track 11 gates; no graph prerequisite.
- [ ] Independently review exact source, outputs and acceptance evidence; retain negative findings and receiving CI.
