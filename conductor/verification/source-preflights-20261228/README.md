# Public-source preflights on 28 December 2026

[The preflight record](preflights.json) captures eleven sequential
`workflow_dispatch` runs of
[`publish-hf.yml`](../../../.github/workflows/publish-hf.yml) on `main`
at `ff3095e3cf847f70cbc22b2853d5033561fbd4a7` between `07:03` and
`07:19` UTC on Monday 28 December 2026, plus two earlier concurrent
dispatches cancelled by the workflow concurrency group.

The prior
[source check index](../source-check-index-20261228/README.md) remains
unchanged. All eleven sequential runs failed without uploading bytes to
Hugging Face. **Analytical admission, CARE approval and publication
remain withheld.**

## Eleven sequential runs

Each archive digest and byte length matched the GitHub Actions API.
Total compressed archive size across the eleven runs is `8,100` bytes.
Exact job IDs, artifact IDs, timestamps, archive SHA-256 digests and
inner `receipt.json` digests appear in [preflights.json](preflights.json).

- `aihw-health` — run `52244532399`, job `161561433981`, `696` B
  - Status: `health_retrieval_failed` (`4x` curl exit `22`, HTTP `403`)
- `abs-geography` — run `52244542044`, job `161561611649`, `929` B
  - Status: `packet_incomplete_or_changed` (`5x` curl exit `22`,
    HTTP `503`)
- `abs-seifa` — run `52244728688`, job `161562073395`, `565` B
  - Status: `source_retrieval_failed` (`3x` curl exit `22`, HTTP `503`)
- `abs-gcp-qld` — run `52244814031`, job `161562332488`, `604` B
  - Status: `packet_incomplete_or_changed` (`1x` curl exit `22`,
    HTTP `503`)
- `abs-seifa-sa2` — run `52244891766`, job `161562578491`, `619` B
  - Status: `sa2_input_changed_or_unavailable` (`1x` curl exit `22`,
    HTTP `503`)
- `accc-mba-reference` — run `52244977570`, job `161562850131`, `674` B
  - Status: `portal_notice_unverified` (`1x` curl exit `22`, HTTP `503`
    on `data_terms`; portal search not requested)
- `acma-rrl-editions` — run `52245094019`, job `161563214811`, `784` B
  - Status: `dated_links_unverified` (`2x` HTTP `200` exact for
    `rrl-terms.txt` and `rrl-format.xlsx`; page curl exit `28` timeout)
- `sa-mbs-months` — run `52245292869`, job `161563844907`, `946` B
  - Status: `packet_incomplete_or_changed` (`1x` HTTP `200` exact for
    `cc_au`; `3x` HTTP `503`; `2x` deadline)
- `aer-ergon-rin` — run `52245640119`, job `161564956356`, `738` B
  - Status: `packet_incomplete_or_changed` (`3x` deadline)
- `accc-site-years` — run `52246077812`, job `161566353795`, `1,030` B
  - Status: `packet_incomplete_or_changed` (`8x` curl exit `22`,
    HTTP `503`)
- `mobile-september` — run `52246240869`, job `161566880399`, `515` B
  - Status: `source_retrieval_failed` (`3x` curl exit `28` timeout)

Only static licence and format documents (`rrl-terms.txt`,
`rrl-format.xlsx` and `cc_au`) returned HTTP `200` matching their locked
digests. Every data archive, portal notice and directory page failed
with HTTP `403`, HTTP `503` or request timeout from GitHub Actions
runners.

## Cancelled concurrent dispatches

Two dispatches from the initial batch were cancelled by the workflow's
concurrency group before creating jobs or receipts and were subsequently
re-dispatched sequentially above:

- Run `52244535762` (`abs-seifa`, replaced by `52244728688`)
- Run `52244538914` (`abs-gcp-qld`, replaced by `52244814031`)

These cancelled entries are preserved separately for audit completeness.
GitHub Actions run metadata does not expose the input string after
cancellation without a receipt; source labels above record the dispatch
sequence.

## Holds and rollback

All eleven receipts record `hub_bytes_uploaded: 0`,
`analytical_admission: false` and `publication_authorised: false`. This
record also keeps `care_approval: false` and preserves every Track 07,
08, 09, 11, 12, 13, 21, 22 and 25 source and research hold.

To revert, remove `conductor/verification/source-preflights-20261228/`
and remove the three dated links added in the Track 21, Track 22 and
Track 25 plans.
