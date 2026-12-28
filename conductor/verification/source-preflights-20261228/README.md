# Public-source preflights on 28 December 2026

[The preflight record](preflights.json) captures eleven sequential
`workflow_dispatch` runs of
[`publish-hf.yml`](../../../.github/workflows/publish-hf.yml) on `main`
at `ff3095e3cf847f70cbc22b2853d5033561fbd4a7` between `07:03` and
`07:19` UTC on Monday 28 December 2026, plus two concurrent dispatches
from the initial batch cancelled by the workflow concurrency group.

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

Each entry below counts **distinct target objects**, not `curl` retry
attempts. For the three inline-bash steps (`aihw-health`, `abs-seifa`
and `mobile-september`), archived `receipt.json` records `curl_exit`
as the transport result. The GitHub Actions job logs (`161561433981`,
`161562073395` and `161566880399`) supply the HTTP `403` and `503`
errors, retry counts and timeout durations.

- `aihw-health` — run `52244532399`, job `161561433981`, `696` B
  - Status: `health_retrieval_failed` (`4` targets: curl exit `22`,
    HTTP `403` in job log)
- `abs-geography` — run `52244542044`, job `161561611649`, `929` B
  - Status: `packet_incomplete_or_changed` (`5` targets: curl exit `22`,
    HTTP `503`)
- `abs-seifa` — run `52244728688`, job `161562073395`, `565` B
  - Status: `source_retrieval_failed` (`1` target, `ABS_SEIFA_SA3_2021`
    workbook: curl exit `22`, HTTP `503` across `3` curl attempts via
    `--retry 2` in job log; `ABS_TERMS` not requested)
- `abs-gcp-qld` — run `52244814031`, job `161562332488`, `604` B
  - Status: `packet_incomplete_or_changed` (`1` target,
    `ABS_GCP2021_QLD_SA2`: curl exit `22`, HTTP `503`)
- `abs-seifa-sa2` — run `52244891766`, job `161562578491`, `619` B
  - Status: `sa2_input_changed_or_unavailable` (`1` target, `terms`:
    curl exit `22`, HTTP `503`; SA2 workbook not requested)
- `accc-mba-reference` — run `52244977570`, job `161562850131`, `674` B
  - Status: `portal_notice_unverified` (`1` target, `data_terms`: curl
    exit `22`, HTTP `503`; CKAN portal search not requested)
- `acma-rrl-editions` — run `52245094019`, job `161563214811`, `784` B
  - Status: `dated_links_unverified` (`2` targets HTTP `200` exact:
    `rrl-terms.txt` and `rrl-format.xlsx`; `1` page target curl exit
    `28` timeout; RRL ZIP archives not requested)
- `sa-mbs-months` — run `52245292869`, job `161563844907`, `946` B
  - Status: `packet_incomplete_or_changed` (`1` target HTTP `200` exact:
    `cc_au`; `3` targets HTTP `503`; `2` targets deadline)
- `aer-ergon-rin` — run `52245640119`, job `161564956356`, `738` B
  - Status: `packet_incomplete_or_changed` (`3` targets: deadline)
- `accc-site-years` — run `52246077812`, job `161566353795`, `1,030` B
  - Status: `packet_incomplete_or_changed` (`8` targets: curl exit `22`,
    HTTP `503`)
- `mobile-september` — run `52246240869`, job `161566880399`, `515` B
  - The job recorded `source_retrieval_failed` for one publisher target,
    `AUDIT_NONALIGNMENT_CSV`. The initial request and two retries each
    timed out after `60002 ms` with zero bytes received (curl exit `28`).

Among publisher receipt observations, only static licence and format
documents (`rrl-terms.txt`, `rrl-format.xlsx` and `cc_au`) returned HTTP
`200` and matched their locked digests.

Before requesting the CSV, the September mobile job checked the pinned
project-owner Hub `rights.json` against its expected size (`1,361` bytes),
SHA-256 and source binding. The workflow records no HTTP status for
that request. In `preflights.json`, `http_status: null` means the status
is unknown. The exact match applies only to the rights file.

Every attempted data archive, portal notice and
directory page failed with HTTP `403`, HTTP `503`, `curl` timeout or
subprocess deadline from GitHub Actions runners, while gated downstream
targets (`ABS_TERMS` in `abs-seifa`, SA2 workbook in `abs-seifa-sa2`,
CKAN portal search in `accc-mba-reference`, and RRL ZIP archives in
`acma-rrl-editions`) were not requested. Runner-observed HTTP
`403`/`503` responses, `curl` timeouts and subprocess deadlines do not
establish publisher root cause, permanent unavailability or upstream
content changes.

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

To withdraw this record, remove `conductor/verification/source-preflights-20261228/`
and restore the complete plan passages changed by #329 in Track 21,
Track 22 and Track 25 to their wording at `9af33db6`. Preserve unrelated
later edits and the prior source check index.
