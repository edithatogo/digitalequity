# Track 20 · Receiving check for PR #326 and local populate parity

[The receiving record](checks.json) binds
[PR #326](https://github.com/edithatogo/digitalequity/pull/326) to its
tested merge tree, hosted archives, receiving push runs and independent
panel reviews. It also notes a local parity check on an unpublished
`edithatogo/populate` patch. **Stage A and Stage B remain open.**

## Accepted change (PR #326)

PR #326 checked whether ideal conditional smoothness sets remain inside
conservative intervals between integer grid ticks across 220 synthetic
designs.

- **Base:** `03edddccca64966cf7de46bc537c4afc66bc42a2`
- **Candidate head:** `be70927c0a751693cf1fab47e83466010a401c92`
- **Tree:** `2d25b4580fb30032552557460103c8a05f91be85`
- **Tested merge:** `20c62e80ae47888ecf4bdbe1d5a6c152313ab8ff`
- **Received on `main`:** `ff3095e3cf847f70cbc22b2853d5033561fbd4a7`
  (`2026-12-28T06:54:44Z`, signed merge commit)
- **Changed files (8):** `.github/opengrep-reviewed-findings.json`,
  `conductor/tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md`,
  `conductor/verification/maintenance-repair-20261220/track15-current-source.json`,
  `docs/conditional-sensitivity.md`, `tests/conditional_ranges.py`,
  `tests/test_continuation_registry.py`, `tests/test_track20_ranges.py`
  and `tools/verify.py`. Exact SHA-256 digests are recorded in
  [checks.json](checks.json).

## Panel reviews on PR #326

An earlier panel reviewed `9033fc02552237ec50052cd1bfd7eb8eafc91146`
(tested merge `5b11a343086499f4fce06b69c5ba73ce37db622f`):
`/root/methods_review/methods-continuous-20261228T064516Z`,
`/root/evidence_review/T20-RANGES-EG-20261228-294` and
`/root/repro_review/repro-review-294-064353`. Following a two-line
clarification in `docs/conditional-sensitivity.md`, the final panel
passed `be70927c`:

- `/root/methods_review/methods-continuous-20261228T065046Z` (`pass`)
- `/root/evidence_review/T20-RANGES-EG-20261228-295` (`pass`)
- `/root/repro_review/repro-review-295-065028` (`pass`)

## Hosted runs and verified archives

On candidate `be70927c`, `19` active checks (`11/11` required)
passed and `12` were skipped across six workflow runs (`52242358289`,
`52242358347`, `52242358726`, `52242358261`, `52242358678` and
`52242356479`). All six receiving push runs on `ff3095e3` succeeded
(`52243303522`, `52243304104`, `52243303131`, `52243304095`,
`52243303471` and `52243304051`).

All `11` PR-event archives matched their GitHub API sizes and digests
(inner member digests appear in [checks.json](checks.json)):

- `cargo-inventory-52242358726-1.zip` (`18029565104`, `33,827` B)
  - `eff589d98dfc062716e0077eda61a6e5b6262b4b6bd4d782a4e381d3acc0176d`
- `maintenance-results-52242358726-1.zip` (`18028322728`, `962` B)
  - `e915ff3f22f56ffa49c3ae0db04d509e0d9b933b20b3e0e8d9b33af188ed7c8c`
- `maintenance-source-52242358678-1.zip` (`18026864712`, `18,322` B)
  - `7b1f220d66e594eb270720cd8fcbc24f0a252d5edbd9eff9637259b4d704f8ff`
- `mutation-52242358726-1.zip` (`18028786267`, `270` B)
  - `310435e615ab2c4b8a8436d57c29614d4a52105d2e50e9d7d32649b2186cb0fd`
- `qualified-dhe-52242358289-1.zip` (`18029320448`, `10,132,446` B)
  - `83c868630860ce1251dc96e74a0a99a43cf52ea8063ada53bdf319882fcd60b8`
- `qualified-outcomes-estimator-52242358261-1.zip` (`18028807066`,
  `5,889` B)
  - `ed304ef6fd23aa627b690b68732dbf5e41cf2be80b10af4299e075b55729dbf2`
- `rust-lcov-52242358726-1.zip` (`18029086758`, `131,057` B)
  - `8c760a7e606326964a577d47870254362b94d99948b86c2708d6146abf87de22`
- `track21-atlas-evidence-52242358347-1.zip` (`18027614902`, `2,279` B)
  - `a30573455ea8d5b5c9cd5ddc590f4e32ed141b31517cdc4b6ef4fc1293b70732`
- `track21-silver-evidence-52242358347-1.zip` (`18028572824`, `7,206` B)
  - `a3a6469aa9c814aa83f29e99909d536c9a154c8b86cc37f9ac6e9a6aeb93b1a3`
- `verification-continuation-52242358678-1.zip` (`18029310822`,
  `75,648` B)
  - `45e55b3d152a68444245e892add2c4ce393b0b7f9743b392378d481261fb0453`
- `verification-contracts-52242358289-1.zip` (`18027094512`, `50,768` B)
  - `922eb5f997fd0e067fb141728e4d9034f090d3071713f175471d2febf4f3af22`

## Remaining decisions and unpublished populate parity

A local read-only check under CPython `3.15.1` compared an unpublished
`edithatogo/populate` largest-remainder (Hamilton) candidate patch
(local commit `a4b4a29` on base
`88024d12691a0284a912bd4aef2b55e8ba138593`) against
`frontier/kairos_populate_fnq_twin.py`. It matched exact integer counts
on all five FNQ cross-product sizes (`1`, `48`, `111`, `500` and
`5,209`), both from exact fractional weights cast to `f64` and via
`synthesize_ipf_json` (max `f64` weight delta `1.14e-13` at `5,209`),
all five areas of the 2,500-household scenario (`240` cells), the sparse
three-cell example (`[2, 4, 4]`, `17` iterations) and all five tie and
near-tie cases.

That patch is **not published upstream** (cross-repo push is outside the
mounted token scope) and is **not pinned** by this repository. It grants
no Stage A or Stage B clearance. `frontier/*.py` mirror retirement, the
shared Manski bounded-treatment provider, the Track 20 PR-4 upstream
crate destination and all Track 11, CARE and publication holds remain
open.

To revert this record, remove `conductor/verification/track20-ranges-20261228/`
and remove the added link on the PR #326 bullet in the
[Track 20 plan](../../tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md).
