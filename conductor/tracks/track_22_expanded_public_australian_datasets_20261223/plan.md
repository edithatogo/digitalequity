# TRACK-22 — Plan

Status: **in_progress** (public-data-first, Australia-only).

- [x] Reconcile the [30 December retained-source recovery](../../verification/data-recovery-20261230/README.md)
  with the historical acquisition attempts. The original ABS geography,
  Queensland Census, SA2/SA3 SEIFA and AIHW HPF76/PHC19 bytes and terms
  are recovered. Keep all previous HTTP failures and changed-edition
  refusals; do not replace their pinned identities with current pages.
- [x] Complete the [independent object/member rights review](../../verification/data-recovery-20261230/rights.json)
  and the [per-track handoff](../../verification/data-recovery-20261230/downstream-handoff.md).
  Three exact ABS boundary ZIPs and 130 exact source members are
  conditionally eligible for the existing publisher. Six whole data
  containers and four HTML terms wrappers retain redistribution holds.
  No new analytical admission, catalogue partition or publication is claimed.
- [!] Receive the staged objects through the existing Track 15 publisher
  and catalogue owner. ADII 2024's 36 original inputs remain missing;
  monthly MBS/PBS, historical radio/service timing, event-scale power,
  independent calibration and source-specific scientific requirements
  remain open where recorded in the handoff.
- [x] Recover all four historical Queensland ED originals and diagnose
  the exact header/literal-period failures. An explicit edition-bound
  reader is prepared in separate PR #338; 33 synthetic tests pass. Its
  implementation remains held for operational adoption. Preserve
  native fields, source-row locators and unqualified historical identity,
  triage, suppression and scientific decisions. No real attendance values
  were extracted locally.
- [x] Retain the [bounded MBA follow-up](../../verification/data-recovery-20261230/mba-acquisition.json):
  four terms/release documents acquired, seven documented routes returned
  HTTP 403, zero original data or guides recovered, no unchanged retries.
  Preserve dataset-specific CC BY 2.5 Australia and the mapping hold.

- [x] Record [16 independent source checks](../../verification/track22-source-rechecks-20261226/README.md)
  on the registered editions. Preserve the eight paired failures and
  separate primary source access from implementation acceptance.
- [x] Record eleven sequential `publish-hf.yml` preflights on `ff3095e3`
  (28 Dec UTC). Among publisher targets, only `rrl-terms.txt`,
  `rrl-format.xlsx` and `cc_au` recorded HTTP `200`. The September mobile
  job also verified the pinned Hub `rights.json` by size and digest.
  It did not record the Hub HTTP status. Each of the three subsequent
  attempts to retrieve the publisher CSV timed out. Every attempted
  archive, page and directory check failed (`403`, `503` or timeout).
  Gated downstream checks remained unrequested. See the
  [28 Dec preflights](../../verification/source-preflights-20261228/README.md).
  All source, rights and calibration holds remain open.

## Slice 1 — `TRACK-22-PR-1`: ACMA RRL Snapshots & Ookla Open Data

- [x] [Match the ACMA terms and format dictionary](../../verification/track22-telecom-20261226/README.md#acma)
  to the historical receipt. Keep technical archive access separate and
  exclude client information.
- [!] Check direct references to dated ZIP files around October 2024
  on the [registered ACMA page](../../../docs/archive-packet-checks.md#radio-register-editions).
  Keep the radio licence and format checks mandatory. Keep all ZIP
  requests out of this screen. [Both checks](../../verification/track22-radio-editions-20261227/README.md)
  matched the two reference documents, then timed out on the page.
  All three months remain unknown.
- [ ] Capture ACMA Radcomms / RRL historical snapshots with 700–3500 MHz site
  parameters and 3G 850/900 MHz decommissioning dates.
- [x] [Register the Ookla Q1 2025 mobile and fixed versions](../../verification/track22-telecom-20261226/README.md#speedtest-by-ookla)
  behind the Platinum non-commercial licence gate. Two trusted runs
  agreed on the SHA-256 receipts. Keep both global objects out of
  analytical and publication layers.

- [!] Verify [six January site editions](../../../docs/archive-packet-checks.md#carrier-annual-editions)
  from Track 08 as an independent schema check for the shutdown study.
  Do not substitute annual deployment metadata for ACMA technical records,
  service dates or local 3G reliance. Both runs returned HTTP 503 for
  all eight objects.

## Slice 2 — `TRACK-22-PR-2`: SEIFA 2021, ADII/GSS, Workforce & MBS/PBS

- [x] Reproduce the locked ADII 2025 report at its published geography.
  [Both hosted runs](../../verification/public-replay-20261226/README.md)
  matched. Keep the dashboard and remaining source requirements separate.
- [~] Ingest ABS SEIFA 2021 (`IRSD`, `IRSAD`, `IER`, `IEO`) at SA1/SA2/SA3 and
  ADII/GSS digital-ability/affordability tables.
  - [!] Recheck the [bounded SA2 IRSD example](../../../docs/archive-packet-checks.md#seifa-2021-sa2-example)
    from Track 00. The [two checks on main](../../verification/track22-seifa-sa2-20261227/README.md)
    received HTTP 503 for the required terms. Neither requested the
    workbook. The [28 December series](../../verification/source-preflights-20261228/README.md)
    and [further SA2 run on #332](../../verification/reconciliation-20261229/README.md#tracks-21-and-22-source-checks)
    also stopped on HTTP 503 for the terms. Both registered SA2 inputs
    were subsequently [recovered exactly](../../verification/data-recovery-20261230/foundation-recovery.json)
    from the retained Track 00 package. Preserve the separate SA3
    edition, prior failures and whole-workbook publication hold; the
    reviewed real comparison still requires trusted Actions execution.
  - [!] Recheck the [2024 ADII dashboard](../../../docs/adii-regional-replay.md)
    at its registered Queensland and Far North Queensland support.
    Two acquisitions matched the script. Page digests differed from
    the lock for terms, methods and help. The chart requests remain
    on hold.
    Keep these modelled labels separate from the report and GSS.
  - [x] Compare the [four reference files](../../verification/track22-adii-references-20261226/README.md)
    separately. Both repeats confirmed the later hashes and literal
    indicators. Keep chart selection on hold pending review of the
    changed terms, methods and help.
- [~] Ingest AIHW NHWDS FTE/100k and monthly Services Australia MBS/PBS
  telehealth item groups across target windows (Healthdirect `NHSD_FHIR`
  remains deferred behind its existing access gate in `sources.md`).
  - [x] Compare the [four Health Workforce Data references](../../../docs/archive-packet-checks.md#health-workforce-data-references)
    with the 20 December Track 09 capture record. Require the same
    rights notice before checking the methods and two different annual
    summaries. [Both runs](../../verification/track22-workforce-20261227/README.md)
    matched all four historical fingerprints. No cells were extracted.
    Keep the separate workforce rate and service capacity questions open.
  - [!] Check the [Services Australia catalogue](../../../docs/archive-packet-checks.md#medicare-processing-months)
    for monthly item listings around December 2023 and October 2024.
    Only the deed matched on both runs. Preserve three HTTP 503
    responses and two timeouts per run.
    Retain the separate service-date, item, attribution and denominator
    requirements. No item file or clinical interpretation follows.

## Slice 3 — `TRACK-22-PR-3`: Energy Reliability, DEA Floods & ED Calibration

- [~] Ingest AER / Ergon / Powerlink public SAIDI/SAIFI reliability tables.
  Begin with the [Ergon 2023–24 workbook screen](../../../docs/archive-packet-checks.md#ergon-energy-reliability-workbook).
  - [x] Exercise [annual feeder summaries](../../../docs/feeder-reliability.md)
    on invented values. Bind the reporting period, denominator,
    operator and inclusion rule. Check rounding and customer weighting
    and show why annual indices cannot identify a Jasper service window.
    Keep the exclusion reports, source identities and use rights separate.
    See the [receiving record](../../verification/source-and-table-checks-20261228/README.md).
  - [x] Compute the [range of customer-minutes within a window](../../../docs/feeder-reliability.md#how-many-minutes-could-fall-inside-a-window)
    under the same invented annual reporting rule. Check that the
    bounds can be attained when an interruption may span either
    edge. Keep reported annual totals, hypothetical event windows
    and observed outage times distinct.
    See the [software checks](../../verification/service-constraints-20261228/README.md).
  - [!] All three Ergon requests timed out twice. Withhold estimates
    pending source, rights, denominator and readback review.
- [!] Check the [RFDS Queensland service page](../../../docs/archive-packet-checks.md#queensland-aeromedical-retrieval)
  for direct links to a Queensland retrieval summary referring to
  December 2023, Cyclone Jasper or the 2023–24 reporting year.
  No linked files, operational records or flight data are requested.
  Keep the event, denominator, geography and reuse decisions open.

  [Both runs](../../verification/track22-rfds-references-20261227/README.md)
  matched the same service page and found no direct PDF targets under
  the specified rule. Neither verified a period summary.
- [~] Ingest BoM AWS, DEA Sentinel-2/Landsat flood extents, and RFDS / QLD ED
  public summaries to ground Cyclone Jasper twin calibration.
  Check [Queensland ED catalogue support](../../../docs/archive-packet-checks.md#queensland-ed-quarterly-catalogue)
  for the Jasper quarter and three comparison periods first. Keep
  attendance estimates and calibration on hold.
  - [!] Recheck the [registered Sentinel-2 water guide](../../../docs/archive-packet-checks.md#sentinel-2-water-guide)
    only after the locked CC BY 4.0 legal code matches. Compare editions,
    direct licence references and literal documentation indicators.
    Keep provisional coverage, accuracy, scene timing and the separate
    Landsat calendar unresolved. Do not request a raster or a catalogue.

    [Both runs](../../verification/track22-sentinel-guide-20261227/README.md)
    matched the legal code and received the same response. Neither
    established the identity of the guide. Retain the two failures.
    - [x] Diagnose [that exact page](../../../docs/archive-packet-checks.md#sentinel-guide-readback)
      with a separate HTML5 parser after rechecking the legal code.
      [Both comparisons](../../verification/track22-sentinel-readback-20261227/README.md)
      reproduced the structural refusal. A second reader found the
      heading and a licence link after reporting 13 parse errors.
      Keep the original rule and every admission decision unchanged.
  - [x] Verify [Brisbane calendar-day bounds](../../../docs/jasper-rainfall.md)
    with synthetic daily rain totals at a single station. Compare the
    difference bounds with hourly placements on 4,096 pairs of period
    groupings and 49 shared totals. Require all 512 quality gaps to
    withhold the comparison.
  - [!] The original data, terms, AWS identity, instrument history,
    observation time, quality convention and site continuity remain
    unverified. Keep station admission and calibration on hold.
  - [!] Recheck the [Jasper Landsat catalogue](../../../docs/archive-packet-checks.md#jasper-landsat-catalogue)
    against the frozen primary and technical control windows. Keep missing
    imagery, pixel support, flood extent and calibration distinct.
    - [x] Check one HTTPS redirect per fixed search after two sets of
      five HTTP 302 responses. Verify both subsequent failures. The same
      response appeared for all five windows and the guide differed.
  - [x] Recover the exact Queensland ED dictionary twice after one
    HTTPS redirect. Both catalogues and licence texts also matched.
  - [!] None of the four expected quarter links matched the frozen rule.
    Keep emergency reporting and calibration held.
  - [x] Check [catalogue labels and later controls](../../verification/track22-ed-labels-20261226/README.md)
    twice. Four distinct leads survived. All exact quarter links
    remain missing. Both jobs failed without requesting a data file.
    Keep the independent edition and period checks open.
  - [x] Observe [file identities](../../../docs/archive-packet-checks.md#four-candidate-file-editions)
    behind the four reviewed alternative links. Require the exact catalogue,
    terms and dictionary again.
    [Both runs](../../verification/track22-ed-files-20261226/README.md)
    matched all seven response digests and sizes.
  - [!] The three candidate CSVs failed the initial format check twice.
    Only the workbook directory passed. Verify earlier layouts,
    reporting periods and reporting units before considering any
    attendance measure. Preserve the calibration hold.
  - [x] Reproduce the seven exact responses and check the
    [older table layouts](../../../docs/archive-packet-checks.md#earlier-table-layouts).
    Compare header structure and third-field period labels separately.
    No data values, reporting-unit identifiers or attendance totals
    may appear in the evidence.
  - [!] Both [layout checks](../../verification/track22-ed-layouts-20261227/README.md)
    failed. Each CSV had 16 named columns and the expected literal
    period labels. The workbook had 15 columns but failed both header
    and period checks. Do not remove fields or assume equivalent
    definitions, periods or reporting units.
  - [x] After reproducing the retained layout checks exactly, compare
    the three complete CSV headers. Test whether their first five
    positions survive an ordered, one-field difference against the
    locked header. Check the workbook period representation separately.
    [Both comparisons](../../verification/track22-ed-comparison-20261227/README.md)
    found the same 16 names in order. No single omission reproduced
    the locked header. The first row and at least one later row
    failed the workbook month test.
  - [!] Keep both failures. Verify reporting-unit identity, period
    coverage and definitions independently before any use. Do not
    edit any table or promote a comparison into a mapping.

## Later recovery supplement — 30 December 2026

The [versioned source supplement](../../verification/data-recovery-20261230/recovery-supplement-v1.md)
records three later availability changes without replacing earlier receipts:

- One exact ADII UI-support original is restored. The historical checkpoint
  had 36 missing originals; 35 remain. Chart responses and historical
  terms/methods/help closure are still required.
- Four exact HWD references, including the original rights notice, are
  restored after their earlier temporary copies were lost. Their permission
  is limited to unaltered personal/internal non-commercial reference with
  notices. No freely reusable workforce dataset or clinical-capacity
  admission follows, and the 2025 medical and 2024 all-profession summaries
  remain separate. The known NPHED workbook failure was not retried.
- One original AIHW HWE 98 monthly PBS ATC Level 1 release is acquired through
  its rendered official download control. The format is ZIP containing XLSX;
  the archive and its original member are one dataset. Original data cells
  were not parsed. Prescription supply month, enrolment-postcode geography,
  age support and per-resident measures require their own qualification;
  they do not supply MBS items or telehealth modalities.

The monthly-data ingestion item remains active. Source admission, typed
mapping, geographic and temporal compatibility, denominator/suppression
checks, trusted Actions execution, canonical registration and publication
retain separate gates. Raw source files and runtime inventories remain
outside Git. The source intake workstream made no shared registry,
publisher, workflow or scientific-method changes.
