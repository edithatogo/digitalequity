# Category-specific potentially preventable hospitalisation outcomes

## Purpose and scope

The category adapter extends the original Total PPH import to five separately
published aggregates in the same immutable AIHW HPF76 release. Each run selects
one category. The first acceptance scope is Cairns – North (SA3 30601) and
Cairns – South (30602), all persons, financial years 2017–18 to 2023–24 at
native ASGS2021 support.

The original source ZIP, metadata, terms, geography and suppression rules are
described in [outcome source admission](outcomes-sources.md). Source files and
derived public outputs stay outside Git. This extension does not establish a
mobile infrastructure effect.

## Explicit selection and compatibility

Existing jobs using `aihw_hpf76_sa3_v1` continue to select Total PPH and must
omit `pph_category`. The new `aihw_hpf76_sa3_category_v1` adapter requires an
explicit selector. A missing, null, misspelled or unsupported selector fails;
Total separations is excluded.

- `pph_category` `total_pph`
  - **Native `PPHGroup`** Total PPH
  - **Native `PPHCondition`** Total PPH
  - **Canonical outcome ID** `potentially_preventable_hospitalisations`
- `pph_category` `acute`
  - **Native `PPHGroup`** Acute
  - **Native `PPHCondition`** Total acute
  - **Canonical outcome ID** `potentially_preventable_hospitalisations_acute`
- `pph_category` `chronic`
  - **Native `PPHGroup`** Chronic
  - **Native `PPHCondition`** Total chronic
  - **Canonical outcome ID** `potentially_preventable_hospitalisations_chronic`
- `pph_category` `vaccine_preventable`
  - **Native `PPHGroup`** Vaccine-preventable
  - **Native `PPHCondition`** Total vaccine-preventable
  - **Canonical outcome ID**
    `potentially_preventable_hospitalisations_vaccine_preventable`
- `pph_category` `acute_and_vaccine_preventable`
  - **Native `PPHGroup`** Acute and vaccine-preventable
  - **Native `PPHCondition`** Total acute and vaccine-preventable
  - **Canonical outcome ID**
    `potentially_preventable_hospitalisations_acute_and_vaccine_preventable`

Total PPH retains definition `aihw_nhapi18_2024_nhmd_hpf76_v1`. Each additional
category uses `aihw_nhapi18_2024_nhmd_hpf76_<pph_category>_v1`. These mappings
are fixed in the reviewed adapter; caller-written labels cannot redefine them.

Example parameters for an otherwise valid import job:

```json
{
  "adapter": "aihw_hpf76_sa3_category_v1",
  "pph_category": "chronic",
  "area_codes": ["30601", "30602"],
  "subgroups": ["All persons"],
  "measure_types": ["count", "crude_rate", "direct_standardised_rate"],
  "max_selected_rows": 2000
}
```

Run the ordinary offline `dhe outcomes import` command with the original source
asset, separate terms snapshot and verified native geography dependency. Each
panel then selects the corresponding exact outcome ID, definition, measure and
subgroup. Public panel admission rechecks the original source/terms bytes,
repeats the bounded extraction with the pinned Python extractor and compares
the complete decoded selection with the producer's saved artifact. It also
checks the frozen category, canonical values/statuses and both count/ERP
companions against those original native records. Refreshing artifact checksums
cannot make edited decoded values authentic.

## Suppression and overlapping categories

Count and ERP records belong to each selected category, area, year and
subgroup. They must not be borrowed from another category, even where displayed
populations would otherwise appear interchangeable. The independent source
audit found actual supports where Total PPH has a published ERP but component
ERPs are suppressed. Null, suppressed, not applicable and observed zero remain
distinct.

All selected original records retain their native flags. The unusual publisher
flag `–` / `Nil or rounded to zero` is not qualified as an exact zero; a
selection containing that flag is rejected. It occurs in ancillary same-day
measures outside the accepted Cairns selection. This extension does not claim
unrestricted national or subgroup acceptance.

Published categories overlap and counts are rounded. Do not sum categories,
subtract them to recover withheld cells, or treat separations as distinct
people. The
[AIHW technical notes](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/about-the-data-source)
explain these source limits. Directly standardised rates preserve Australia's
2001 reference population and cannot be reconstructed using the attached total
count and ERP alone; see
[AIHW methods](https://www.aihw.gov.au/reports/primary-health-care/potentially-preventable-hospitalisations-2017-2024/contents/technical-notes/about-the-methods).

## Verification

The independent standard-library audit reads the publisher ZIP without calling
the production extractor. It found 70 Cairns category/area/year cells, each
with eight native measures, and 210 canonical observations for the three
supported measures across five separate imports. Original record ordinals,
bytes and companion hashes provide the reference values.

`tests/qualify_outcomes_categories.py` exercises category selectors, legacy
compatibility, missing/duplicate companions and category-specific suppression
through the native CLI. Its optional public qualification compares against the
independent source reference, verifies producer manifests and preserves unknown
public exposures. The
[P1 qualification receipt](../conductor/verification/track-06-sources/p1-categories.json)
records 37 passed native cases, all 210 independently checked public
observations, exact historical Total PPH compatibility and five passed
descriptive report replays. The [review](reviews/track-06-source-categories.md)
records the two corrected provenance findings and their native before/after
proofs.

The wider
[Track 06 follow-ons](../conductor/archive/track_06_intervention_outcomes_20261214/follow-ons.md)
remain open: additional datasets/releases, operational histories, independent
comparison support, covariate/design qualification and scientific/community
interpretation are separate requirements.
