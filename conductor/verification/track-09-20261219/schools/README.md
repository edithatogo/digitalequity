# Track 09 school primary care review

Which Queensland schools were listed for student primary care on 1 April 2026?
The
[Department of Education roster](https://education.qld.gov.au/students/student-health-safety-wellbeing/primary-healthcare-services-in-schools)
lists **70 distinct schools** across eight education regions. Five of the seven
Far North Queensland listings have a single candidate education centre after
checking for other campuses. The education region has its own boundaries. The
counts cannot describe access for all residents.

## What the list establishes

NP indicates an explicit nurse practitioner. Unknown refers to unspecified
provider type. One and multiple refer to candidate education centres per entry.

| Programme | Listed | NP | Unknown | One | Multiple |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPs in State Schools | 50 | 9 | 41 | 46 | 4 |
| Health Practitioners in Primary Schools | 20 | 0 | 20 | 20 | 0 |

Both programmes describe no-cost care for eligible students one day per week.
The secondary programme specifies school terms. The
[secondary funding page](https://education.qld.gov.au/about-us/budgets-funding-grants/grants/state-schools/specific-purpose/gps-in-state-schools-program)
and
[primary funding page](https://education.qld.gov.au/about-us/budgets-funding-grants/grants/state-schools/specific-purpose/health-practitioners-in-primary-schools-program),
updated 11 November 2026, corroborate the published totals. Funding does not
establish subsequent attendance, staffing or uninterrupted operation. An
unmarked entry leaves provider type unknown. The zero denotes no explicit
annotation in that group.

The
[five 2026 school site files](https://www.data.qld.gov.au/dataset/queensland-state-schools-geographic-information)
contain 1,593 points representing 1,288 distinct centre codes. The files
include overlapping year levels and a centre on Norfolk Island. Keep leading
zeros and letters. Match school labels after normalising punctuation, the SS
and SHS abbreviations and the special-school P–12 suffix. There are **67 unique
name matches**. Three other labels span several campus names. One exact match
also has a separately coded junior school. Withhold all four from site
assignment. The remaining **66** identify school centres only. Repeated points
for these candidates agree within 0.00000002 degrees on each axis. No point was
selected as a clinic entrance.

## Verification and decisions

Two parsers agreed on every programme, school, education region and provider
annotation. A separate comparison with campus-specific labels confirmed the
fourth ambiguity. These checks used the same public releases and provide no
independent evidence of service delivery.

The [original receipt](execution-v1.json) preserves the first two fingerprints.
Those fingerprints recorded both disputed and absent matches as null. The
current check also binds each decision and its sorted set of candidate centre
codes. Removing P–12 normalisation changes a two-campus hold to an unmatched
record and now fails. Substituting another disputed code also fails. Ordering
or repeating the same centre across layers does not affect this decision.

The [source lock](source-lock.json) binds all ten originals. The
[separate rights review](rights-review.json) covers the school list, each
funding page, the departmental terms and exclusions, the geographic catalogue
and all five site files. The geography catalogue alone cannot establish reuse
rights for programme text. The atlas checker verifies the ten originals and
this review in a private temporary directory. It then checks the publisher
bytes again before parsing. No change to the frozen source directory is needed.

The [current receipt](execution.json) records 13 school tests, 12 atlas
readiness tests, two identical positive replays and 17 refusals. Each original
was changed by one byte at constant length in an isolated copy. Further
challenges covered symbolic links, a change after dossier verification, output
reuse, absent or altered review evidence, a changed temporary review and loss
of campus normalisation. No failed check produced a report or replaced a prior
result.

Use the retained local copies at the paths in the lock under `SRC` and a new
external file at `OUT`. Check for Python 3.15.1 before continuing. A changed
release requires a new review.

```sh
test "$(.venv/bin/python --version)" = "Python 3.15.1" || exit 1
.venv/bin/python -I -B tests/test_school_primary_care.py -v
.venv/bin/python -I -B tests/test_health_atlas_readiness.py
.venv/bin/python -I -B tools/school_primary_care.py --offline --source-root \
  "$SRC" --output "$OUT"
```

The expected CLI result is a verified aggregate report with GP facility
admission blocked. Identity, currency, capability, completeness and native
geography for a GP service remain insufficient. Keep GP counts and appointment
capacity unavailable. No individual records, school lists or maps are exported.
Track 09 remains open.

© The State of Queensland (Department of Education). State of Queensland
(Department of Education) 2026. Programme labels and education centre data were
normalised, compared and counted under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with the
[department’s exclusions](https://qed.qld.gov.au/copyright-statement). The
checks confer no authority to publish.
