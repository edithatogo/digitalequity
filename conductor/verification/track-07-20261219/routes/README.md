# Track 07 PR3 road inventory

Can the National Audit road plan supply a denominator for the
[September 2026 non-alignment cases](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage/national-audit-mobile-coverage-mobile-coverage-non-alignments)?
**No.** The
[department](https://www.infrastructure.gov.au/media-communications/regional-communications-programs/better-connectivity-plan-regional-and-rural-australia/national-audit-mobile-coverage)
describes proposed routes. Its
[planning viewer](https://spatial.infrastructure.gov.au/portal/sharing/rest/content/items/2c2a2ffb0a9d47e7b0e50590da86ee66/data?f=json)
records omissions and replacement routes in `widgets.widget_6.config.text`.

## What the road services contain

On 19 December 2026 each all-feature count agreed with a separate query for
distinct service object IDs.

| National plan | Service layer | Polyline features |
| --- | --- | ---: |
| Pilot | [0](https://spatial.infrastructure.gov.au/server/rest/services/Pilot_Audit_Roads_DITRDCA_2024/MapServer/0) | 13,901 |
| Main year 1 | [0](https://spatial.infrastructure.gov.au/server/rest/services/Main_Audit_Roads_DITRDCA_2024/MapServer/0) | 254,432 |
| Main year 2 | [1](https://spatial.infrastructure.gov.au/server/rest/services/Main_Audit_Roads_DITRDCA_2024/MapServer/1) | 292,956 |
| Main year 3 | [2](https://spatial.infrastructure.gov.au/server/rest/services/Main_Audit_Roads_DITRDCA_2024/MapServer/2) | 238,132 |

IDs identify features within a layer. The queries ran separately and cannot
certify a simultaneous snapshot. No geometry was retrieved. Services declare
EPSG:4326 in decimal degrees. Do not treat `Shape_Length` as metres or add
feature counts across years. The
[main service](https://spatial.infrastructure.gov.au/server/rest/services/Main_Audit_Roads_DITRDCA_2024/MapServer)
combines transport and freight networks, strategic links and government
selections. Its schemas change in year 3. None records visits, test dates,
operator, completion or outcomes. No documented key connects these lines to the
case file's tile or batch and feature identifiers. The 7,180 records in the
earlier structural check remain cases only. That check also retained a feedback
and prediction conflict.

The
[pilot](https://spatial.infrastructure.gov.au/portal/sharing/rest/content/items/39c2b7ee3e164e92b6afbd3430ea36a0?f=json)
and
[main](https://spatial.infrastructure.gov.au/portal/sharing/rest/content/items/6c099487f4f14857a5db771ca7960731?f=json)
items credit the Australian Government infrastructure department and state
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with third-party
caveats. Check OpenStreetMap provenance before geometry reuse. The audit CSV
and carrier files need their own evidence of permitted use.

## Which coverage release applies

The planning viewer identifies coverage at **31 January 2025** from the
[ACCC publication of 12 November 2025](https://www.accc.gov.au/by-industry/telecommunications-and-internet/mobile-services-regulation/mobile-infrastructure-report/mobile-infrastructure-report-2025).
This dates that overlay only. The
[October methodology, physical page 14](https://www.infrastructure.gov.au/sites/default/files/documents/national-audit-of-mobile-coverage-methodology-fact-sheet-october2025.pdf#page=14)
references 2024. Neither the planning viewer nor later interactive map changes
establish the model used for individual September cases.

[ACCC guide v6, section 3](https://data.gov.au/data/dataset/4b472a18-d0fa-409c-994a-ab17162bcb90/resource/769c78a5-14c4-4742-9844-78a38aad7825/download/accc-mobile-infrastructure-report-data-release-data-interpretation-guide-v6.pdf)
describes historical maps through January 2026. The
[catalogue](https://data.gov.au/data/api/3/action/package_show?id=accc-mobile-infrastructure-report-data-release)
lists CC BY 2.5 Australia. Those maps predate the new standard.

The
[13 November amendment](https://www.accc.gov.au/by-industry/telecommunications-and-internet/telecommunications-industry-record-keeping-and-reporting-rules/audit-of-telecommunications-infrastructure-assets-record-keeping-rules/2026-amendments-to-record-keeping-rules)
first covers **31 January 2027**, due to the regulator by **1 March 2027**.
[Rule 7(1)(d)](https://www.accc.gov.au/system/files/Audit%20of%20telecommunications%20infrastructure%20assets%20record%20keeping%20rules%202026_0.pdf?download=y#page=9)
requires separate Good, Moderate and Basic files by technology. The
[explanatory statement, physical pages 7 and 13](https://www.accc.gov.au/system/files/Audit%20of%20telecommunications%20infrastructure%20assets%20record%20keeping%20rules%202026%20-%20Explanatory%20Statement.pdf?download=y#page=7)
excludes a mandatory No Coverage file and anticipates possible publication in
late 2027. Recheck the actual release, terms and complete domain then. Missing
coverage remains unknown. The
[standard, section 8(6)–(7)](https://www.legislation.gov.au/F2026L00381/asmade/text)
establishes no general entitlement to extract the published maps.

## Offline reproduction

Retain the 20 exact JSON responses in the [manifest](sources.json) under their
listed names in an external directory `F`. Live requests may return a new
edition. The [qualification](qualification.json) separates source hashes,
references and author checks. No raw objects or ID lists enter Git.

```sh
.venv/bin/python -IBS tests/test_audit_route_inventory.py
.venv/bin/python -IBS tests/test_audit_route_inventory.py --sources "$F"
.venv/bin/python -IBS tools/audit_route_inventory.py --offline --sources "$F"
```

## Review report

The author review of `0aafdda` found seven failing mutation cases. Fixes in
`bb31d44` passed the targeted checks.

- [x] **Scope and style**. The
  [verifier](../../../../tools/audit_route_inventory.py) uses the existing
  bounded file reader. Ruff checks passed. The CLI writes a summary to stdout
  only.
- [x] **Tests**. Six
  [fixture tests](../../../../tests/test_audit_route_inventory.py), three
  retained-source tests and six CLI refusals passed. A separate jq distinct
  count matched all four layers. These checks use the same underlying
  responses.
- [!] **Plan compliance remains partial**. The public frame of completed visits
  and the licensed compatible carrier evidence remain unresolved. Independent
  integration review is pending.

### Medium — inconsistent service definitions

[Lines 102–144](../../../../tools/audit_route_inventory.py#L102) now reject a
Boolean substituted for either numeric layer ID, conflicting spatial reference
codes, null table metadata and disagreement about geometry type. The original
source hashes already prevented substitution in the locked replay.

### Medium — dates could exchange roles

[Lines 87–99](../../../../tools/audit_route_inventory.py#L87) now check the
label accompanying each date and reject a date swap. No observation was
reassigned.
