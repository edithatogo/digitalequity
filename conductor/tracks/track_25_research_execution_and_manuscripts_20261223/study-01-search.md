# Study 01 supplementary search register

26 December 2026 (Australia/Brisbane). Searches used the PubMed public index
and Crossref works metadata. No date, language or design filters. The four
PubMed topic searches used relevance ordering and all returned pages.
The two Crossref bibliographic queries used the first 15 results each
in relevance order. They provide a bounded comparison, with no claim of
systematic coverage. D is a targeted PubMed lookup for six DOIs. It
returned three matches. A parser warning for three suffixes means absence
from D cannot establish absence from PubMed. P1 was rerun without a
phrase that the index warned about. Both versions yielded the same five
PMIDs. Only the corrected query enters the log.

## Exact searches

- **P1** (5 hits used) `Australia*[tiab] AND (SA3[tiab] OR "Statistical Area Level 3"[tiab] OR SEIFA[tiab] OR "digital inclusion"[tiab]) AND (telehealth[tiab] OR telemedicine[tiab])`
- **P2** (2 hits used) `Australia*[tiab] AND ("digital inclusion"[tiab] OR "digital divide"[tiab]) AND (spatial[tiab] OR geograph*[tiab] OR atlas[tiab] OR Medicare[tiab]) AND (health[tiab] OR healthcare[tiab])`
- **P3** (3 hits used) `Australia*[tiab] AND ("potentially preventable hospitalisations"[tiab] OR "potentially preventable hospitalizations"[tiab]) AND (SA3[tiab] OR "Statistical Area Level 3"[tiab] OR "digital inclusion"[tiab] OR telehealth[tiab] OR "digital divide"[tiab])`
- **P4** (29 hits used) `Australia*[tiab] AND (telehealth[tiab] OR telemedicine[tiab]) AND (spatial[tiab] OR geograph*[tiab]) AND (inequit*[tiab] OR disparit*[tiab] OR socioeconomic[tiab] OR "digital divide"[tiab] OR deprivation[tiab])`
- **D** (3 hits used) `10.1016/j.healthplace.2026.103671[doi] OR 10.1038/s44482-025-00008-0[doi] OR 10.5694/mja2.52562[doi] OR 10.1177/1329878x231202274[doi] OR 10.1111/ajr.12628[doi] OR 10.1186/s12888-026-08784-6[doi]`
- **C1** (15 hits used) `Australian digital inclusion index telehealth geographical access health equity rural Australia`
- **C2** (15 hits used) `Australian small-area hospitalisations Medicare spatial accessibility socioeconomic inequality SA3 Australia`

## Screening decisions

Of 72 records (39 topic results, 30 Crossref records and 3 targeted DOI
matches), five were duplicates by lower-case DOI, leaving 67. Retain
direct Australian small-area health, digital inclusion or spatial access
comparators and the equity policy review. Exclude at title/abstract
screening when the record lacks a directly comparable geography, service
or equity method (including clinical delivery, unrelated exposures and
non-Australian settings). Two papers received full-text assessment, five
additional comparators received abstract assessment and two are leads from
titles only. Numeric links identify the PubMed record. The 23 December
web search remains separate from these counts.

| DOI | PubMed | Searches | Decision |
| --- | --- | --- | --- |
| [10.1002/jfa2.70156](https://doi.org/10.1002/jfa2.70156) | [42083119](https://pubmed.ncbi.nlm.nih.gov/42083119/) | P4 | exclude · outside comparison |
| [10.1007/978-981-13-9863-6_11](https://doi.org/10.1007/978-981-13-9863-6_11) | — | C2 | exclude · outside comparison |
| [10.1007/s10037-025-00253-z](https://doi.org/10.1007/s10037-025-00253-z) | — | C2 | exclude · outside comparison |
| [10.1007/s40980-021-00093-8](https://doi.org/10.1007/s40980-021-00093-8) | — | C2 | exclude · outside comparison |
| [10.1016/j.cities.2017.03.003](https://doi.org/10.1016/j.cities.2017.03.003) | — | C2 | exclude · outside comparison |
| [10.1016/j.cities.2020.102819](https://doi.org/10.1016/j.cities.2020.102819) | — | C2 | exclude · outside comparison |
| [10.1016/j.healthplace.2026.103671](https://doi.org/10.1016/j.healthplace.2026.103671) | [42107453](https://pubmed.ncbi.nlm.nih.gov/42107453/) | D, C1 | abstract · Queensland digital health station location and need |
| [10.1016/j.hlc.2013.12.005](https://doi.org/10.1016/j.hlc.2013.12.005) | [24548637](https://pubmed.ncbi.nlm.nih.gov/24548637/) | P4 | exclude · outside comparison |
| [10.1016/j.hlc.2026.06.021](https://doi.org/10.1016/j.hlc.2026.06.021) | [42457476](https://pubmed.ncbi.nlm.nih.gov/42457476/) | P2, P4 | exclude · outside comparison |
| [10.1016/j.jocn.2025.111715](https://doi.org/10.1016/j.jocn.2025.111715) | [41172888](https://pubmed.ncbi.nlm.nih.gov/41172888/) | P4 | exclude · outside comparison |
| [10.1016/j.rmed.2024.107847](https://doi.org/10.1016/j.rmed.2024.107847) | [39490937](https://pubmed.ncbi.nlm.nih.gov/39490937/) | P4 | exclude · outside comparison |
| [10.1038/s44482-025-00008-0](https://doi.org/10.1038/s44482-025-00008-0) | — | C1 | title · equity policy review in initial screen |
| [10.1071/ah15106](https://doi.org/10.1071/ah15106) | — | C2 | exclude · sepsis admission trends outside the selected outcome set |
| [10.1071/py21235](https://doi.org/10.1071/py21235) | [35143741](https://pubmed.ncbi.nlm.nih.gov/35143741/) | P3 | exclude · outside comparison |
| [10.1080/00049182.2021.1964161](https://doi.org/10.1080/00049182.2021.1964161) | — | C2 | exclude · outside comparison |
| [10.1080/00918369.2022.2060057](https://doi.org/10.1080/00918369.2022.2060057) | [35452366](https://pubmed.ncbi.nlm.nih.gov/35452366/) | P2 | exclude · outside comparison |
| [10.1080/07293682.2025.2473389](https://doi.org/10.1080/07293682.2025.2473389) | — | C2 | exclude · outside comparison |
| [10.1089/jayao.2017.0080](https://doi.org/10.1089/jayao.2017.0080) | [29746187](https://pubmed.ncbi.nlm.nih.gov/29746187/) | P4 | exclude · outside comparison |
| [10.1093/acprof:oso/9780198516187.003.0006](https://doi.org/10.1093/acprof:oso/9780198516187.003.0006) | — | C1 | exclude · outside comparison |
| [10.1093/ijpp/riag158](https://doi.org/10.1093/ijpp/riag158) | [43038030](https://pubmed.ncbi.nlm.nih.gov/43038030/) | P1 | exclude · outside comparison |
| [10.1097/01.ede.0000362265.40079.6c](https://doi.org/10.1097/01.ede.0000362265.40079.6c) | — | C2 | exclude · outside comparison |
| [10.1111/1747-0080.12603](https://doi.org/10.1111/1747-0080.12603) | [31957210](https://pubmed.ncbi.nlm.nih.gov/31957210/) | P4 | abstract · Australian dietetic access atlas |
| [10.1111/ajr.12628](https://doi.org/10.1111/ajr.12628) | [32390209](https://pubmed.ncbi.nlm.nih.gov/32390209/) | D, C1 | exclude · broadband commentary with no abstract for method assessment |
| [10.1111/ajr.12663](https://doi.org/10.1111/ajr.12663) | — | C1 | exclude · outside comparison |
| [10.1111/ajr.12816](https://doi.org/10.1111/ajr.12816) | — | C1 | exclude · regional workforce distribution only, LGA method covered by comparator |
| [10.1111/ajr.12927](https://doi.org/10.1111/ajr.12927) | — | C1 | exclude · outside comparison |
| [10.1111/ajr.12961](https://doi.org/10.1111/ajr.12961) | — | C1 | exclude · outside comparison |
| [10.1111/ajr.70159](https://doi.org/10.1111/ajr.70159) | — | C1 | exclude · outside comparison |
| [10.1111/idj.12379](https://doi.org/10.1111/idj.12379) | [29383697](https://pubmed.ncbi.nlm.nih.gov/29383697/) | P1, P4 | exclude · outside comparison |
| [10.1111/imj.70181](https://doi.org/10.1111/imj.70181) | [41031522](https://pubmed.ncbi.nlm.nih.gov/41031522/) | P4 | exclude · outside comparison |
| [10.1111/inm.12769](https://doi.org/10.1111/inm.12769) | [32808431](https://pubmed.ncbi.nlm.nih.gov/32808431/) | P4 | abstract · mental health workforce on LGA support |
| [10.1111/j.1440-1584.2010.01130.x](https://doi.org/10.1111/j.1440-1584.2010.01130.x) | — | C1 | exclude · outside comparison |
| [10.1111/jep.13460](https://doi.org/10.1111/jep.13460) | [32857482](https://pubmed.ncbi.nlm.nih.gov/32857482/) | P3 | exclude · outside comparison |
| [10.1136/bmjopen-2021-052315](https://doi.org/10.1136/bmjopen-2021-052315) | [35177446](https://pubmed.ncbi.nlm.nih.gov/35177446/) | P4 | exclude · outside comparison |
| [10.1177/00207640241311846](https://doi.org/10.1177/00207640241311846) | [39825772](https://pubmed.ncbi.nlm.nih.gov/39825772/) | P1 | full text · later SA3 psychiatry series, suppression sensitivity |
| [10.1177/08830738251339960](https://doi.org/10.1177/08830738251339960) | [40398494](https://pubmed.ncbi.nlm.nih.gov/40398494/) | P4 | exclude · outside comparison |
| [10.1177/1329878x231202274](https://doi.org/10.1177/1329878x231202274) | — | C1 | title · geographical digital inclusion in Australia |
| [10.1177/1357633x261426060](https://doi.org/10.1177/1357633x261426060) | [42029665](https://pubmed.ncbi.nlm.nih.gov/42029665/) | P4 | exclude · outside comparison |
| [10.1177/1357633x261503051](https://doi.org/10.1177/1357633x261503051) | [43066562](https://pubmed.ncbi.nlm.nih.gov/43066562/) | P4 | exclude · outside comparison |
| [10.1177/17455057261502030](https://doi.org/10.1177/17455057261502030) | [42948877](https://pubmed.ncbi.nlm.nih.gov/42948877/) | P4 | abstract · travel-time modelling of surgical service access |
| [10.1186/1471-2458-14-1270](https://doi.org/10.1186/1471-2458-14-1270) | [25511206](https://pubmed.ncbi.nlm.nih.gov/25511206/) | P1 | exclude · outside comparison |
| [10.1186/s12889-020-08912-1](https://doi.org/10.1186/s12889-020-08912-1) | [32448173](https://pubmed.ncbi.nlm.nih.gov/32448173/) | P4 | exclude · outside comparison |
| [10.1186/s12889-026-27579-8](https://doi.org/10.1186/s12889-026-27579-8) | [42129716](https://pubmed.ncbi.nlm.nih.gov/42129716/) | P4 | exclude · outside comparison |
| [10.1186/s12913-024-11710-9](https://doi.org/10.1186/s12913-024-11710-9) | [39394094](https://pubmed.ncbi.nlm.nih.gov/39394094/) | P4 | exclude · outside comparison |
| [10.1186/s12913-026-15390-5](https://doi.org/10.1186/s12913-026-15390-5) | [43120295](https://pubmed.ncbi.nlm.nih.gov/43120295/) | P4 | exclude · outside comparison |
| [10.1186/s12982-024-00271-1](https://doi.org/10.1186/s12982-024-00271-1) | — | C1 | exclude · outside comparison |
| [10.1542/peds.147.3_meetingabstract.675](https://doi.org/10.1542/peds.147.3_meetingabstract.675) | — | C1 | exclude · outside comparison |
| [10.2139/ssrn.7726819](https://doi.org/10.2139/ssrn.7726819) | — | C2 | exclude · outside comparison |
| [10.2196/18046](https://doi.org/10.2196/18046) | [33258781](https://pubmed.ncbi.nlm.nih.gov/33258781/) | P3 | exclude · outside comparison |
| [10.2196/64582](https://doi.org/10.2196/64582) | [40460425](https://pubmed.ncbi.nlm.nih.gov/40460425/) | P4 | exclude · outside comparison |
| [10.2196/80386](https://doi.org/10.2196/80386) | [41592169](https://pubmed.ncbi.nlm.nih.gov/41592169/) | P4 | exclude · outside comparison |
| [10.2196/89927](https://doi.org/10.2196/89927) | [42492057](https://pubmed.ncbi.nlm.nih.gov/42492057/) | P4 | exclude · outside comparison |
| [10.2196/91778](https://doi.org/10.2196/91778) | [42269684](https://pubmed.ncbi.nlm.nih.gov/42269684/) | P4 | exclude · outside comparison |
| [10.22605/rrh5754](https://doi.org/10.22605/rrh5754) | [32949485](https://pubmed.ncbi.nlm.nih.gov/32949485/) | P4 | exclude · outside comparison |
| [10.22605/rrh8024](https://doi.org/10.22605/rrh8024) | [37883790](https://pubmed.ncbi.nlm.nih.gov/37883790/) | P4 | exclude · outside comparison |
| [10.22605/rrh8236](https://doi.org/10.22605/rrh8236) | [37853501](https://pubmed.ncbi.nlm.nih.gov/37853501/) | P4 | exclude · outside comparison |
| [10.31128/ajgp-02-24-7155](https://doi.org/10.31128/ajgp-02-24-7155) | [40043285](https://pubmed.ncbi.nlm.nih.gov/40043285/) | P4 | exclude · outside comparison |
| [10.3233/shti190791](https://doi.org/10.3233/shti190791) | — | C1 | exclude · outside comparison |
| [10.3389/fdgth.2024.1399325](https://doi.org/10.3389/fdgth.2024.1399325) | — | C1 | exclude · outside comparison |
| [10.3389/fpubh.2023.1014302](https://doi.org/10.3389/fpubh.2023.1014302) | [36935672](https://pubmed.ncbi.nlm.nih.gov/36935672/) | P1 | full text · SA3 psychiatry, IRSD and suppression |
| [10.3390/ijerph19020905](https://doi.org/10.3390/ijerph19020905) | [35055727](https://pubmed.ncbi.nlm.nih.gov/35055727/) | P4 | exclude · outside comparison |
| [10.34196/ijm.00118](https://doi.org/10.34196/ijm.00118) | — | C2 | exclude · outside comparison |
| [10.5198/jtlu.2017.1097](https://doi.org/10.5198/jtlu.2017.1097) | — | C2 | exclude · outside comparison |
| [10.5694/j.1326-5377.2008.tb01561.x](https://doi.org/10.5694/j.1326-5377.2008.tb01561.x) | [18241174](https://pubmed.ncbi.nlm.nih.gov/18241174/) | P4 | exclude · outside comparison |
| [10.5694/mja12.11539](https://doi.org/10.5694/mja12.11539) | — | C2 | exclude · outside comparison |
| [10.5694/mja2.52562](https://doi.org/10.5694/mja2.52562) | [39688101](https://pubmed.ncbi.nlm.nih.gov/39688101/) | D, C2 | abstract · GP claims, disadvantage and remoteness at SA3 |
| [10.7717/peerj.14213/supp-4](https://doi.org/10.7717/peerj.14213/supp-4) | — | C2 | exclude · outside comparison |
