# Deterministic Study 01 review documents

This preparation slice contains the reviewed templates and instructions. The
executable formatter and its test are prepared in
[draft PR #336](https://github.com/edithatogo/digitalequity/pull/336) ,
at frozen revision `1d3cf72f92803e1d68234e80ad1746d6ec8a0b3d`. They are **not
received on main**. The
[implementation handoff](./implementation-handoff-v1.json)
requires the operational owner's current-source inventory and test adoption.
Use that exact companion checkout for the commands below until receiving.

The formatter is a presentation layer for the existing Study 01 summary
functions.
It adds no estimator, source reader, workflow, publishing service or authority
flag that can enable release. The command produces empty shells. The separate
test driver exercises the same formatter on invented observations using the
existing `paired_frames` and `describe` functions.

Use the repository's CPython 3.15.1 and declared dependencies. From the root:

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_study01_report.py
.venv/bin/python -I -B tools/study01_report.py --output-dir /tmp/study01-shells-new
.venv/bin/python -I -B tests/test_study01_report.py --demo-output /tmp/study01-synthetic-new
```

Choose fresh external directories; overwriting and indirect/symlink paths are
refused. The invented fixture contains the two required frame sizes but no
actual area measurements. Every numerical CSV row and both graphical/text
views identify the synthetic demonstration. `UNAVAILABLE`, `PENDING` and zero
remain different. Exact fractions survive formatting; floating-point
conversion is used only to position an already computed share in the SVG.

## Outputs and scope

- **Output:** `manuscript-source.json`
  - **Purpose:** Exact draft SHA256, repository path and immutable commit
    permalink; follow source/supplement links in that pinned checkout
- **Output:** `coverage.csv`
  - **Purpose:** M1 cells and paired/available denominators, separately by
    scope/outcome
- **Output:** `contrasts.csv`
  - **Purpose:** Existing M2 summary statistics with source units, period and
    reference issue
- **Output:** `context.csv`
  - **Purpose:** Existing standalone M3 area summaries
- **Output:** `support.csv`
  - **Purpose:** Existing M4 label/support diagnostics
- **Output:** `coverage.svg`
  - **Purpose:** Plot of already computed paired shares; no pooled denominator
- **Output:** `review.md` , `review.json` , `review.typ`
  - **Purpose:** Readable and typeset review views of the summaries
- **Output:** `formatting-receipt.json`
  - **Purpose:** Formatter/input-summary and output digests, with both authority
    flags false

These are staging views of the
[complete table/figure worklist](../study01/table-figure-shells.json), not all
final manuscript tables, supplements or maps. For example, source inventory,
missingness reasons, provenance, actual uncertainty and scientific decisions
must accompany a real execution. The CSVs retain the full five-number and IQR
summaries; the compact PDF shows selected columns and points to those CSVs.
The formatter does not validate source provenance, disclosure safety or
methodological applicability. Its receipt certifies formatting only.
The source reference requires a Git checkout and a committed manuscript. It
does not detach the manuscript from its repository-relative references or
claim that its source revision has received scientific or publication approval.

The in-memory API `write_bundle(output, paired, contexts)` is reserved for
staging summaries from the separately admitted Actions run. It has no file
input option or raw-data path. The future caller must supply its own accepted
source, analytical and review receipts; the formatting manifest cannot
substitute for those. Output remains internal and publication remains false.
The `synthetic=True` argument labels the known test fixture; it is not an
evidence gate for an arbitrary caller's data.

## Typst and existing conventions

The unchanged `lib.typ` is copied from Repository Standards commit
[`6874349bd7089e488f40b107d9d3417fb01d1788`](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/templates/typst/lib.typ)
,
Git blob `002158a4eb0437b26a5943714e3efab448cb178f`. Its MIT notice is retained
in `LICENSE.upstream`. The new formatter and review template are Apache-2.0;
source-data and research publication rights remain separate.

Use that starter's verified Typst **0.15.1** and Typstyle **0.15.4**. Their
Linux x86-64 release digests are respectively
`a6d077d0a95eed5a2eba715b2dae06be954f624ccbf85758a03f389ded33118c`
for the Typst archive and
`3a07eccb9e7153354015b13911a50cbcc07c2b10afaf753e1f41e54076793537`
for Typstyle. These are the
[upstream starter pins](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/templates/typst/.github/workflows/ci.yml)
,
not new dependencies in the analysis environment. Do not download fonts or
Typst packages during a replay; the template uses bundled New Computer Modern.

```sh
typstyle --check conductor/tracks/track_25_research_execution_and_manuscripts_20261223/preparation/report/review.typ
typst compile --root /tmp/study01-synthetic-new \
  /tmp/study01-synthetic-new/review.typ /tmp/study01-synthetic-new/review.pdf
pdfinfo /tmp/study01-synthetic-new/review.pdf
pdftotext /tmp/study01-synthetic-new/review.pdf /tmp/study01-synthetic-new/review.txt
```

The template suppresses variable document dates, reads JSON as data and never
evaluates it as Typst source. Confirm the PDF renders legibly, retains the
synthetic/internal label and has the expected text. Repeat compilation and
compare bytes in the recorded toolchain. This local rendering exercise does
not claim conformance with every upstream publishing workflow or authority to
release a PDF. Future tool/font changes require their own render check.

## Receiving and maintenance

The five focused tests cover exact known summaries, native units, absence of a
pooled FNQ+national count, null/zero distinctions, admission refusal,
fresh-output rules, synthetic labelling and deterministic bytes. The existing
test fixture and analytical modules supply the data; no second arithmetic
implementation is introduced.

The [versioned handoff](./implementation-handoff-v1.json) asks workstream 2's
sole writer to adopt the current-source inventory and explicit continuation
test. The integration reviewer rejected moving the executable outside the
configured scan to evade the inventory failure. It remains at `tools/` in
the companion draft PR. This document/template branch changes no shared
verification driver, scan declaration or workflow. Its hosted checks cannot
qualify the deferred executable. A real-input binding is likewise deferred
to the qualified source/execution workstream.

After executable adoption, rollback removes the formatter, its focused test
and template integration together. It does not change the accepted protocol,
source manifests,
historical receipts, analytical modules, publication controls or source locks.
