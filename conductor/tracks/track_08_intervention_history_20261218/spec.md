# TRACK-08 — Telecom intervention histories and operational evidence

## Purpose and inherited scope

This track implements the outstanding substantive requirements below; it does
not rewrite the acceptance boundaries of archived Tracks 00–06.

- T06-F01
- T04-F01
- T04-F02

## Dependencies

Track dependencies: TRACK-00, TRACK-04, TRACK-06.

Source IDs refer to the [source register](../../sources.json). Each acquired
release additionally needs exact bytes, source-specific terms and an admission
receipt. A catalogue entry alone is insufficient.

- `INFRA_MBSP_LAYER`
- `INFRA_MBSP_PROGRAMME`
- `OPTUS_OUTAGE_REGISTER`
- `TELSTRA_OUTAGE_REGISTER`
- `TPG_OUTAGE_REGISTER`
- `ACMA_OUTAGE_REGISTER_RULES`

- `FNQROC_MOBILE_2019`
- `INFRA_FOI_24_436`
- `INFRA_FOI_24_258`
- `QLD_JASPER_RECOVERY`
- `INFRA_MBSP_R4`
- `TCICA_CONNECTIVITY`
- `QLD_LOCALITY_NAMES`
- `MTDG_WUJAL_SERIES`
- `ACCC_MIR_DATA`
- `QLD_CADASTRE_HISTORY`
- `QLD_MBSP_2016_ESTIMATES`
- `QLD_MBSP_2017_DELIVERY`

## Functional requirements

### Inventory

Capture complete funded-site selections with stable counts and membership,
first regional then national; retain original status fields.

### Timing adjudication

Classify actual start, bounded operational interval, forecast, funding and
current status separately. Record source excerpts, geography, conflicting
evidence, closure and reversal possibilities.

### Outage validation

Admit permitted provider outage records with native start/end, timezone, area
and network scope; only validate scenarios against outages with compatible
asset links and observation coverage.

## Acceptance criteria

- Funding and Complete labels never become actual commissioning dates.
- Interval timing remains an interval and uncertain controls remain unknown.
- National inventories include omitted/changed records and verify response completeness.
- Outage-preview rights unresolved means no admitted causal or validation input.

## Execution and limits

Acquisition is separate from offline analysis. Prefer freely accessible,
legally reusable primary sources; controlled-access options remain optional
where independent work can proceed. Raw public snapshots and derived data stay
outside Git; only compact qualification receipts enter version control. Use
fresh output directories, source hashes, native geography and explicit
unknown/suppressed states. No new spend, credentials, publication or
operational clinical claims.
