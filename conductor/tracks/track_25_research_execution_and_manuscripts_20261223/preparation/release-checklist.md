# Research disclosure and governance checklist

Preparation version 1, 30 December 2026 (Australia/Brisbane). Applies to
Studies 01–07 and to each proposed manuscript, supplement, map, data file
and later revision. **All actual research release decisions remain open.**

Use this checklist alongside the existing [Track 14 worklist](../../../verification/continuation-20261218/reporting/claim-review.json)
and its [pinned checker](../../../../tools/publication_readiness.py).
Passing that checker verifies the historical preparation record. It does
not approve a new analysis, paper, upload or public release. The
[Study 01 layout check](../../../../docs/study01-disclosure.md) screens
field names, not actual tables. Existing atlas/publication controls and
their upstream owners remain unchanged.

## Record a decision against the exact material

For every row below record: study ID; table/figure/file IDs; candidate code
revision and output digest; evidence references; accountable decision-maker
and their role; disposition (`pending`, `changes_required`, `approved_for_named_use`
or `not_applicable_with_reason`); date; rationale; conditions; and the
superseded record. Blank fields remain missing evidence. A software-generated
status or agent-panel review cannot stand in for the named person's or
institution's decision. Record any actual private approvals in the authorised
private workspace; publish only a permitted status/reference.

| Check | Technical evidence that can be prepared | Decision still required | Present disposition |
| --- | --- | --- | --- |
| Source identity | Original edition, exact byte and terms digests, original/derivative relationship, approved readback and source-cell records | Source owner/rights reviewer accepts the exact intended use and any exceptions | Pending exact originals and use-specific review |
| Attribution and journal licence | Source-specific credit lines and rights matrix for text, data, maps and code | Rights reviewer and authors accept the final attribution and compatibility with the intended publication licence | Pending; Apache-2.0 for code does not license research data |
| Fixed support | Native geography and vintage, observation period, expected keys, source population, missingness and denominators | Scientific reviewer accepts the eligible population and limitations for each claim | Study 01 definitions accepted; new output review pending |
| Statistical disclosure | Complete output inventory; source flags; publisher suppression rules; cross-table layout screen; missing-versus-zero labels | Disclosure reviewer checks actual cells, consequential suppression and external information | No real table screened or cleared |
| Indigenous data governance | Impact assessment for each proposed geography, comparison and narrative; CARE worklist | Appropriate Indigenous governance representatives and institution determine authority, benefit, conditions and interpretation | Pending; no outreach authorised |
| Ethics and institutional governance | Secondary-data protocol, privacy/group-harm assessment, sources and planned use | Institution/ethics body determines applicable review, exemption or approval and any governance permissions | Undetermined; no exemption asserted |
| Scientific acceptance | Locked estimands, deviations log, source/denominator checks, sensitivity outputs and independent reviews | Scientific reviewers and authors accept the exact findings and strength of claims | Protocol acceptance only; actual results review pending |
| Reproducibility | Source/code/runtime/output identities, FNQ-before-national run chain, retained failures and independent replay | Reproducibility reviewer accepts the executed package and permitted availability statement | Partial historical support only; full snapshot missing |
| Authorship and declarations | Draft CRediT roles, funding, conflicts, acknowledgements and AI assistance statement | Actual contributors confirm authorship, roles and declarations; coauthors approve the final paper | Not supplied; do not infer authors or “nil” declarations |
| Publication action | Final output inventory, rights and review decisions, selected destination and action | Owner and any required institution/coauthors authorise that specific submission, upload, DOI or release | Not authorised |

## Source-specific rights and attribution preparation

The [accepted support manifest](../study-01-source-support.json) retains
the exact identities; avoid transcribing digests into another independent
source of truth. Each source below needs a use-specific rights entry for the
particular table, figure or supplementary file.

| Source | Required evidence and attribution preparation | Boundary |
| --- | --- | --- |
| AIHW HPF76 | Recover the manifest's original archive and its distinct original copyright snapshot. Cite AIHW, report title, table, release and period; verify exceptions before approving a credit line. | The original archive and terms remain required. A current copyright page cannot replace the locked snapshot. |
| AIHW PHC19 | Recover its separately locked archive and original terms; cite AIHW, Medicare-funded services report, table, release and financial year. | Do not borrow HPF76's terms identity. Crude service rates use the publisher's financial-year-start ERP. |
| ABS SEIFA SA3 2021 | Verify the locked workbook and terms, identify IRSD/SA1 distribution at ASGS2021 SA3 support and supply the exact product attribution. | Product exceptions remain separate. Preserve scored usual residents and the unexplained population reconciliation residual. |
| ADII 2025 report | Cite the authors/publisher and exact 2025 report based on 2024 collection; verify CC BY-NC-SA 4.0 text/data terms and the requested use. | Exclude logos. Retain noncommercial/share-alike obligations; check the intended journal's licence compatibility. |
| ADII dashboard 2024 wave | Bind provider map IDs, state, wave, metric, original terms and admitted derivative revision. Supply the verified dashboard credit line and retrieval date. | No verified ABS vintage or admitted SA3 allocation. The four conflicting NT14 values remain blank. Derivative rights do not certify raw redistribution. |

The failed [28 December source preflights](../../../verification/source-preflights-20261228/README.md)
are preserved. Four AIHW requests returned HTTP 403; the ABS workbook
request returned HTTP 503 before terms retrieval. These are observations
from those runs, not assertions that the sources can never be recovered.
Source acquisition and medallion acceptance stay with workstream 1.

For subsequent studies extend this matrix from their own locked sources.
In particular, reviewed conditions on crowd measurements, provider coverage,
road/network data, outage records and costs must remain separate. Do not
apply the Study 01 source licences to an expanded portfolio by inheritance.

## Statistical disclosure: review the whole release

1. Inventory every table, panel, exact percentage, ratio, map tooltip,
   downloadable file and previous release using the same populations.
   Bind the inventory to final output digests. Review supplements and
   alternative views together with the paper.
2. Record the publisher's actual suppression rules and any additional
   approved protection. There is no universal small-cell threshold in this
   package. A numerical zero, suppressed cell, nil-or-rounded flag,
   unavailable value and not-applicable cell must remain distinguishable.
3. Apply primary and consequential suppression to the complete inventory.
   Check totals, complements, exact shares, ratios, overlapping outcomes,
   nested geographies and differences between editions. Do not include
   hidden values or recovery calculations in the checklist or review logs.
4. Use `review_coverage_layout` as a bounded structural screen. An
   `unresolved` result is not a disclosure pass: integer constraints,
   extreme totals, rounding, local knowledge and nonlinear combinations
   still need assessment. Disclosure safety cannot be inferred from the
   exhaustive synthetic layout exercise.
5. Review FNQ and national outputs jointly. The six FNQ SA3s are nested in
   the 340-area frame; never add their denominators. The four outcomes per
   area are repeated opportunities, not independent people. No overlapping
   PPH categories may be summed, and standardised rates must not be used
   to reconstruct counts.
6. Have the disclosure reviewer approve the final, reduced view and
   document any withheld output. Re-review when inputs, layout, rounding,
   supplementary material or previous-publication context changes.

## Indigenous governance and ethics assessment

CARE covers collective benefit, authority to control, responsibility and
ethics. Assess effects on Aboriginal and Torres Strait Islander peoples
across every relevant output, including ordinary SA3 maps and narratives.
The software's explicit ILOC/IARE checks are a structural minimum, not a
complete assessment. Prepare questions about authority, purposes, benefit,
potential group harms, interpretation and future use; do not invent community
endorsement, appoint representatives, or contact anyone under this task.
The affected interpretation/release remains held until appropriate governance
decisions actually exist. See [GIDA's CARE principles](https://www.gida-global.org/careprinciples)
and the [AIATSIS Code of Ethics](https://aiatsis.gov.au/sites/default/files/2020-10/aiatsis-code-ethics.pdf),
especially applicability and the four principles (printed pp. 5–7 and 12–23).

As checked on 30 December 2026, NHMRC states that the **2025 National
Statement** took effect on **23 June 2026**. Use the
[official current-edition guidance](https://www.nhmrc.gov.au/research-policy/ethics/national-statement-ethical-conduct-human-research)
in the institutional assessment. The institution must decide the appropriate
pathway for this specific secondary-data work, including privacy, group harm,
governance and any exemption basis. Public aggregate inputs alone do not
establish an exemption. Record the body, decision, reference, date and
conditions; until then the manuscript's ethics statement is pending.

## Reproducibility, availability and interpretation

The execution package must bind the accepted protocol, original files and
terms, approved medallion/readback receipts, exact code revision, producer and
runtime versions, both ordered Actions runs, output digests and independent
source-cell/denominator review. Preserve every failed check and deviation.
Do not replace original evidence with a newly generated manifest that attests
only to its own inputs. Retain real assets outside Git and routine CI artifacts.

Draft availability wording, to complete after execution and rights review:

> The source code and explicitly synthetic verification inputs are identified
> by the final code revision [pending]. Original source editions, access routes
> and applicable terms are listed in the source register. Derived research
> outputs are [availability decision pending]. The complete analytical snapshot
> and its execution identifiers are [pending]. Access and redistribution remain
> subject to source-specific conditions; no unrestricted release of original
> files is asserted.

The final statement must name actual access routes and restrictions, including
which results can be reproduced from public materials. Do not promise
unrestricted data “on request” or claim a public dataset exists before it does.

Interpret the Study 01 evidence as area-level description and support
accounting. Keep the different financial years and rate definitions visible;
retain ecological and denominator limitations, uncertainty that cannot be
estimated, the population residual, the absence of an admitted SA3 ADII
exposure, and the distinction between zero eligible joins and zero association.
Any stronger causal, clinical or economic claim needs its own accepted evidence.

## Final authority boundary

The panel can accept preparation or scientific evidence within its scope.
It cannot grant source rights, ethics approval, Indigenous/community authority,
coauthor consent or the owner's publication decision. Complete the checklist
against the final package before requesting any such action. This version
authorises none of submission, public research release, DOI minting, data
upload or external outreach.
