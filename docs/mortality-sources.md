# Mortality source reproductions

Track 09 carries the avoidable-mortality requirement from T06-F02. Two offline
supplements reproduce published source measures and retain their different
geographies, periods and statistical definitions. Their outputs stay outside
Git and the routine CI artifacts.

- **Property:** Source

  **PHIDU LGA supplement:** December 2026 Social Health Atlas, by-sex mortality
  sheet

  **AIHW national supplement:** June 2026 Deaths in Australia workbook, Table
  S6.3

- **Property:** Observation support

  **PHIDU LGA supplement:** Native ASGS 2021 LGA of usual residence

  **AIHW national supplement:** Australia, by sex and registration year

- **Property:** Time

  **PHIDU LGA supplement:** One 2019–2023 observation window

  **AIHW national supplement:** Published annual observations, 1997–2024

- **Property:** Rates

  **PHIDU LGA supplement:** Average annual, indirectly age-standardised rates
  and SDRs

  **AIHW national supplement:** Separate crude rates and directly
  age-standardised rates

- **Property:** Standardisation

  **PHIDU LGA supplement:** Publisher Australian standard and mean 2019–2023 ERP
  basis

  **AIHW national supplement:** Direct standardisation to the 30 June 2001
  Australian ERP

- **Property:** Revision state

  **PHIDU LGA supplement:** 2019–2021 final; 2022–2023 preliminary, as stated by
  this release

  **AIHW national supplement:** Through 2021 final; 2022 revised; 2023–2024
  preliminary

- **Property:** Source terms

  **PHIDU LGA supplement:** CC BY-NC-SA 3.0 Australia; retain PHIDU attribution
  and conditions

  **AIHW national supplement:** Source-specific AIHW copyright review in its
  locked supplement

The two rate series retain different standardisation and time support. Do not
pool them, interpret their differences as treatment effects, or turn the PHIDU
window into five annual observations. Neither supplement assigns treatment,
controls, provider geography or local exposure.

## PHIDU execution

Use the existing repo-local Python 3.15.1 environment and declared description
dependencies. Acquire the exact workbook, notes and licence captures named in
the [mortality source lock](../conductor/verification/track-09-20261220/mortality/source-lock.json)
into an external directory. Copy its reviewed
[method record](../conductor/verification/track-09-20261220/mortality/review.json)
there as `mortality-review.json`. Preserve the earlier workforce and ED lock.

The current captured licence HTML has different bytes from the earlier release
capture. This supplement pins the new bytes separately; it does not replace the
historical terms or reuse an earlier affirmative method review.

```sh
.venv/bin/python --version  # Must be Python 3.15.1
.venv/bin/python -I -B tools/phidu_mortality.py --offline --scope qld \
  --source-root "$INPUTS" --output "$OUTPUTS/phidu-qld.json"
.venv/bin/python -I -B tools/phidu_mortality.py --offline --scope aust \
  --source-root "$INPUTS" --regional "$OUTPUTS/phidu-qld.json" \
  --output "$OUTPUTS/phidu-aust.json"
```

Both destinations must be new and external to the checkout. The national run
first reproduces Queensland and requires the exact regional output. It then
checks every shared Queensland measure and disclosure decision against the
national workbook, allowing only the different source row addresses.

The Queensland output contains 78 native LGAs and the existing fourteen-LGA FNQ
selection. The national output contains 544 native LGAs. Unknown addresses and
uncoded publisher comparator rows are excluded from the LGA records. The three
previously identified national geography omissions remain explicit.

### Mortality-specific disclosure and number handling

The mortality key withholds counts 1–4. Published zero and five remain valid
source values. A withheld Number keeps all six linked numeric measures
withheld. The original significance marker is retained separately, including
the national Sandstone block whose significance cell is blank.

Fractional Number values are copied exactly and marked
`fractional_number_unresolved`. There are seven such Queensland sex groups and
58 nationally. The FNQ selection contains three, all for Cook. Their
interpretation as individual death counts remains unresolved; no rounding,
subtraction from a total or reconstruction of a suppressed component is allowed.
`number_is_whole` records a property of the published number, not scientific
admission or permission to aggregate.

Every output group preserves the published rate, confidence bounds, SDR,
significance, sex and original source address. The adapter does not estimate a
denominator from a standardised rate or add confidence intervals of its own.

## AIHW execution

The [AIHW source lock](../conductor/verification/track-09-20261220/aihw-mortality/source-lock.json)
and [method review](../conductor/verification/track-09-20261220/aihw-mortality/review.json)
bind the separate workbook and supporting terms. Table S6.3 supplies 84
sex/year records and 336 published numeric measures. Its time basis is year of
registration; the source warns that older editions used a different reference
year convention. Preserve the source's revision state for each year.

The table's percentage denominator is all deaths below age 75. It is distinct
from the population denominator of the crude rate and the reference population
used for direct age standardisation. This national table supplies no FNQ annual
observations or local comparison group.

Place the six original source captures at the paths named in the AIHW lock,
including its exact method review as `aihw-mortality-review.json`. The output
must be a new path outside the checkout.

```sh
.venv/bin/python -I -B tools/aihw_mortality.py --offline \
  --source-root "$AIHW_SOURCE_ROOT" --output "$AIHW_OUTPUT"
.venv/bin/python -I -B tests/verify_aihw_mortality.py --offline \
  --source "$AIHW_SOURCE_ROOT/AIHW-PHE-229-report-supplementary-tables.xlsx" \
  --report "$AIHW_OUTPUT"
```

The independent reader checks all 336 measures and twelve 2024 comparison cells
against the same workbook's S6.1 totals. That second table shares the source
lineage; it does not provide independent mortality ascertainment.

## Verification and remaining acceptance

The continuation profile includes synthetic tests for both readers. Actual
source qualification is an explicit external run, separately checked against
the original workbook XML. Compact qualification receipts retain source and
output digests and refusal evidence; raw workbooks and derived rows remain
outside Git.

The [PHIDU qualification](../conductor/verification/track-09-20261220/mortality/qualification.json)
and [AIHW qualification](../conductor/verification/track-09-20261220/aihw-mortality/verification.json)
record the exact reader and output identities. To reproduce the independent
PHIDU checks, run each scope after generating its output:

```sh
.venv/bin/python -I -B tests/verify_phidu_mortality.py --scope qld \
  --source-root "$INPUTS" \
  --source-lock \
    conductor/verification/track-09-20261220/mortality/source-lock.json \
  --output "$OUTPUTS/phidu-qld.json" --report "$OUTPUTS/qld-verification.json"
.venv/bin/python -I -B tests/verify_phidu_mortality.py --scope aust \
  --source-root "$INPUTS" \
  --source-lock \
    conductor/verification/track-09-20261220/mortality/source-lock.json \
  --output "$OUTPUTS/phidu-aust.json" --report "$OUTPUTS/aust-verification.json"
```

The independent verifiers use standard-library workbook XML and import no
production reader. Both bind the complete accepted output bytes, so an altered
interpretation or release claim fails even when numerical cells still agree.

These reproductions remain Python tabular supplements. A qualified native
`dhe` import, causal identification, scientific/community interpretation and
publication decisions require their own evidence. Track 09's operating-site,
service-capability, workforce-allocation and denominator requirements remain
open. The earlier PPH, Medicare, workforce and ED receipts retain
their original scopes.
