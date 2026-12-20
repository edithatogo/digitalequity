# Jasper disruption and restoration checks

What can public records establish about electricity customers and mobile users
during the December 2023 cyclone and subsequent flooding in Far North
Queensland? Queensland reports an event-wide electricity supply milestone. The
mobile record has no equivalent recovery date.
[Track 08 outage validation](../../../tracks/track_08_intervention_history_20261218/plan.md)
and
[Track 12 empirical validation](../../../tracks/track_12_disaster_resilience_20261218/plan.md)
remain blocked.

## One source edition

The
[Queensland Reconstruction Authority plan](https://www.qra.qld.gov.au/sites/default/files/2025-02/2023-24_State_Recovery_and_Resilience_Plan.pdf#page=2)
identifies itself as a consultation draft in June 2024, version 1.0,
DOC/24/33617. The
[other public address](https://www.qra.qld.gov.au/sites/default/files/2024-08/PUBLISHED_2023-2024_State_Recovery_and_Resilience_Plan_10_July_2024.PDF)
returned identical bytes despite the filename. Count this edition once.
[Source inventory](restoration-lock.json).

- Pages 12 and 21 report mobile users offline. Preserve the qualification on
  page 21 of up to 30,000. Page 24 labels its figure as people losing access.
  Neither label establishes distinct subscribers, towers, a population
  denominator or a provider-specific incident.
- Page 12 describes peak electricity disruption in customers. Page 62 separates
  40,000 customers affected during the cyclone from a further 10,000 affected
  by flooding the following week. Page 21 uses an approximate household count.
  Page 24 uses homes, with figures current to 20 May 2024. Keep each unit and
  time basis separate. No combined count or rate is calculated.
- [Page 62](https://www.qra.qld.gov.au/sites/default/files/2025-02/2023-24_State_Recovery_and_Resilience_Plan.pdf#page=62)
  includes generation as a way of supplying electricity. It reports a ten-day
  bound and a deadline of 24 December. The interval origin is unspecified.
  Landfall on 13 December cannot supply that origin. The record gives no
  permanent grid repair time or mobile restoration time.

The
[frozen Landsat comparison window](../../continuation-20261218/hazards/jasper/protocol.json)
places landfall within 13–18 December. The supply deadline is later. No outage
observations for the 11–16 November comparison window enter this check. The
earlier Cairns selection rectangle and radar acquisition times have no role in
assigning outages.

## Reference and discovery limits

The [exclusion record](excluded.json) preserves five directly inspected
references and four discovery leads. The verifier accepts none of them as
inputs.
[Ergon](https://www.aer.gov.au/system/files/2024-12/Ergon%20Energy%20-%20Cost%20Pass%20Through%20Application%20-%20Tropical%20Cyclone%20Jasper%20-%20October%202024.pdf#page=26)
distinguishes recovery for customers losing supply at landfall from later flood
impacts.
[Cook Shire](https://www.cook.qld.gov.au/wp-content/uploads/2024/09/Cook-Shire-Council-Post-TC-Jasper-External-Review-2024-.pdf#page=25)
distinguishes contact with Rossville on 20 December from a restoration report
on 24 December. Its next page describes January electricity work elsewhere. No
shared reporting base, continuous local supply or carrier identity follows.

[Telstra](https://www.infrastructure.gov.au/sites/default/files/documents/rtirc-2024-telstra-submission.pdf#page=71)
uses different site categories for network power loss and mobile impacts. Their
overlap is unknown. The Optus case study lacked retrievable bytes and a public
inquiry submission repeats a news report. These sources cannot validate
individual sites or independent restoration histories.

## Offline reproduction

Use the [verification record](qualification.json) and
[implementation review](review.md). From the repository root, set `INPUTS` to
the external directory containing `qra.pdf` and `cc-by.html`. The reader checks
their exact bytes before invoking Poppler. The twelve selected text regions and
their combined fingerprint are fixed for this edition. A changed source or
interpretation requires review.

```sh
.venv/bin/python -IBS tests/test_jasper_restoration.py
.venv/bin/python -IBS tools/jasper_restoration.py --offline --source-root "$INPUTS"
.venv/bin/python -IBS tests/test_jasper_restoration.py --source-root "$INPUTS"
```

© The State of Queensland (Queensland Reconstruction Authority) June
2024. Selected and summarised by the project under
[CC BY 4.0 International](https://creativecommons.org/licenses/by/4.0/), as
declared on page 2. No images, underlying documents or third-party material are
redistributed.
