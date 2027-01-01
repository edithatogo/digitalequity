# Targeted literature and citation refresh

Version 1.0.0; searched 30 December 2026, Australia/Brisbane. Preparation
only. This supplements the [accepted search](../../study-01-search.md) and
[novelty decision](../../study-01-novelty.md); neither is replaced.

## Purpose, scope and reproducibility

The 26 December screen already assessed the closest Study 01 comparisons.
Repeating a full search four days later would add little. This bounded
refresh checks their identities again, looks for additional spatial
comparators, and supplies the methods and service-planning context needed
for Studies 02–07. It does not claim an exhaustive review or priority.

[PubMed queries and decisions](pubmed-searches-20261230.json) retain exact
queries, date filter, sort, requested and returned counts, continuation
offsets, titles, identifiers and inclusion rationale. Six searches returned
49 records before deduplication. The first, broad Australian telehealth
query returned mainly adjacent clinical/service studies; the fifth query
narrowed to spatial, SA3 or socioeconomic work. The sixth sought a primary
health-service continuity example after Cyclone Yasi. Searches with more
than ten matches were deliberately capped at their first ten results.
Relevance ordering and publication-date ordering are recorded separately.
Unretrieved pages remain unreviewed. Truncated author, keyword or MeSH lists
are recorded; selected citations were retrieved with sufficient metadata
for the cited identity. No full text was obtained in this refresh.

[Crossref queries and decisions](crossref-searches-20261230.json) retain
four exact bibliographic queries, their first ten ranked results, query
URLs, response digests and title-screening decisions. Crossref's very large
`total-results` counts reflect fuzzy bibliographic matching, not eligible
study counts. None is a systematic-review denominator. The rural
inequality query retrieves Park's existing comparator and an additional
Australian panel study; the 3G query retrieves adjacent telehealth material
and does not establish that no shutdown study exists.

[Selected PubMed citations](selected-pubmed-citations-20261230.json) and
[independent Crossref DOI checks](crossref-doi-verification-20261230.json)
separate citation identity from evidential strength. Crossref records
retain online and print dates where available. For example, Saxby and
Zhang appeared online in December 2024 and in the 2025 journal issue;
Asaria et al. appeared online in 2015 and in the 2016 issue. These are not
different studies. The ADII report DOI is verified through
[DataCite](datacite-adii-20261230.json), after Crossref returned 404.
Its empty metadata rights list supplies no permission to reuse report
content. Use the existing source-specific rights record.

**Inclusion rule.** Retain Australian primary research with directly relevant
geographical support or service-access constructs, original methodological
papers needed to explain an accepted analysis, and reporting standards.
Use adjacent reviews only as explicitly labelled context. Exclude unrelated
clinical interventions, international Medicare billing commentary,
books/chapters and duplicates from the new claim set. The search records
retain these exclusions; a bibliographic title alone supports identification
and prioritisation for reading, not substantive findings.

**Limitations.** This is a single-screen, targeted preparation exercise with
limited Crossref depth, abstract-level assessment and no forward-citation
census. There was no systematic risk-of-bias appraisal. No effect estimates
are imported into the project. Full-text appraisal remains necessary if a
later manuscript uses more detailed claims. Web retrieval of several
Crossref endpoints failed; ordinary HTTPS retrieval using the configured
certificate trust succeeded. Those failures and the ADII Crossref 404 are
retained in the machine-readable records, rather than treated as absence
of evidence. No external correspondence was sent.

## Verified claim boundaries

| Study/use | Source and reading depth | Claim supported for preparation | What it cannot establish |
| --- | --- | --- | --- |
| 01, prior Australian work | [Yeatman et al., 2023](https://pubmed.ncbi.nlm.nih.gov/36935672/) and [Meehan et al., 2025](https://pubmed.ncbi.nlm.nih.gov/39825772/); PubMed abstracts and Crossref identities | National SA3 psychiatry service inequity has already been analysed using Medicare and disadvantage measures. | Novelty of mapping, individual access, GP modality from total PHC19 attendances, or permission to infer suppressed counts. |
| 01/02, GP access context | [Saxby and Zhang, 2025](https://pubmed.ncbi.nlm.nih.gov/39688101/); abstract and DOI check | GP bulk billing and out-of-pocket costs have been studied at SA3 support by disadvantage and remoteness. | The project's PHC19 totals contain affordability, appointments, need or visit-level information. |
| 01/02, construct separation | [Alam et al., 2019](https://pubmed.ncbi.nlm.nih.gov/31518858/); abstract and DOI check | A regional Queensland household survey studied reported eHealth access and its correlates. | A household effect from area-level ADII, or transportability of its estimated associations to FNQ. |
| 02, existing digital inequality concept | [Park, 2017](https://doi.org/10.1016/j.jrurstud.2015.12.018) and [Ali et al.](https://doi.org/10.1080/10438599.2019.1664708); title and Crossref metadata only in this refresh | Digital inequality, remoteness and social exclusion are established research topics; these are targeted full-text comparators. | A newly discovered concept of double exclusion, or detailed findings not re-read here. |
| 01/02, geographic access | [Flitcroft et al., 2026](https://pubmed.ncbi.nlm.nih.gov/42107453/) and [Wood et al., 2026](https://pubmed.ncbi.nlm.nih.gov/42948877/); abstracts and DOI checks | Queensland health-station geography and national travel-time service access have already been analysed. | That a station location, surgical service route or needs index validates the accepted GP journey definition. |
| 01/06, additional comparison | [Woon et al., 2026](https://pubmed.ncbi.nlm.nih.gov/42830714/); abstract and DOI check | State/territory telepsychiatry variation and policy-associated changes have been studied. | SA3 digital exposure, the effect of 3G closure, or a comparable source frame. |
| 03, information value | [Jackson et al., 2019](https://pubmed.ncbi.nlm.nih.gov/32165869/); abstract and DOI check | Value of information can relate decision loss to parameters and defined research designs within an evidence-synthesis model. | An empirical value for an unobserved dataset, unidentified health effect or unspecified study. |
| 03, implementation and budget | [Heath, 2022](https://pubmed.ncbi.nlm.nih.gov/35034542/) and [Fairley et al., 2020](https://pubmed.ncbi.nlm.nih.gov/32845233/); abstracts and DOI checks | Implementation constraints and the research budget matter when valuing and allocating research. | A free study, instantaneous implementation, additive overlapping EVPPI or justification for a new estimator here. |
| 04, validation | [Roberts et al., 2017](https://doi.org/10.1111/ecog.02881); publisher-deposited abstract in Crossref | Structured data motivate carefully chosen blocked validation; blocking can create extrapolation. | Clinical validity of an area-level hinge model, or success on real SA3 data. Application to this project is a methodological inference. |
| 05, service continuity | [Lawlor et al., 2014](https://pubmed.ncbi.nlm.nih.gov/25859689/); primary service survey abstract and DOI check | A post-Yasi staff-support service was evaluated as a practical continuity intervention. | Jasper outage intervals, remote consultation availability or causal health consequences. |
| 05, contextual background only | [Ryan et al., 2015](https://pubmed.ncbi.nlm.nih.gov/25544290/); review abstract and DOI check | The review identifies infrastructure and service issues relevant to chronic disease continuity after cyclones. | Primary Jasper measurements or transferable numerical effect parameters. |
| 06, event design | [Lopez Bernal et al., 2017](https://pubmed.ncbi.nlm.nih.gov/27283160/); tutorial abstract and DOI check | Timing, a prespecified impact model, seasonality, autocorrelation and time-varying confounding matter in interrupted time series. | That five selected months satisfy an ITS design. The accepted five-month comparison remains descriptive. |
| 06, sensitivity | [Rambachan and Roth, 2023](https://doi.org/10.1093/restud/rdad018); publisher-deposited abstract and DOI check | Sensitivity analysis for violations of parallel trends depends on explicit restrictions; causal parameters can be only partially identified. | A data-free identification certificate or interpreting the project's synthetic bound as a confidence interval. |
| 06, future method reference | [Callaway and Sant'Anna, 2021](https://doi.org/10.1016/j.jeconom.2020.12.001); Crossref identity only in this refresh | Identifies the established multiple-period DiD reference already relevant to the method owner. | A recommendation to activate staggered estimation without verified staggered timing; no new substantive claim is drawn here. |
| 07, distributional analysis | [Asaria et al., 2016](https://pubmed.ncbi.nlm.nih.gov/25908564/), [Love-Koh et al., 2019](https://pubmed.ncbi.nlm.nih.gov/31104729/) and [Yang et al., 2020](https://pubmed.ncbi.nlm.nih.gov/32608317/); abstracts and DOI checks | DCEA needs distributions of health and costs, explicit social judgements and sensitivity to socioeconomic inputs. | Observed subgroup benefits, QALYs, opportunity costs or a community-approved equity preference. |
| Reporting | [STROBE](https://doi.org/10.1371/journal.pmed.0040296) and [RECORD](https://doi.org/10.1371/journal.pmed.1001885); identities independently checked here | The manuscript drafter can bind the reporting checklist to the correct editions. | Design validation, an ethics determination or empirical execution. See the manuscript's separate reading and applicability assessment. |

## Research decision

Keep the accepted Study 01 measurement question and the existing order for
Studies 02–07. No new study is justified by this refresh. The contribution
to test is whether explicit support accounting changes what can be
reported or acted upon in this source combination. Existing studies already
cover geographical inequity, digital exclusion, access mapping and
distributional methods. A reproducible negative finding about compatibility
can be useful; publication potential depends on demonstrated consequence,
not the presence of a new software pipeline. See the
[portfolio assessment](../portfolio/readiness-matrix.md) and
[execution addenda](../portfolio/execution-addenda-v1.md).
