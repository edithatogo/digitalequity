# Track 15: retained LCOV count reconciliation

This is a read-only diagnostic of **already completed** GitHub Actions runs,
not a replacement for the existing coverage parser or a fresh qualification
run. No runner, additional package, token or dataset is required.

The three original
[standards automation runs](https://github.com/edithatogo/digitalequity/actions/workflows/standards-automation.yml)
are `50600769877` (PR), `50810578693` (main push) and `50815165836`
(main push). Their individually SHA-256-bound ZIPs each contain one
byte-identical
`lcov.info`. `artifact-manifest.json` identifies the required local ZIP names,
run identities and separately reported GitHub artifact digests.

## Offline replay

Download **the original ZIP artifacts** from the three linked GitHub runs to a
private directory. Copy `artifact-manifest.json` alongside the archives; do
not substitute newly generated coverage or repackage an archive. From this
source directory, use the **verified repository Python 3.15.1 interpreter**:

```sh
python -I -c 'import sys; assert sys.version_info[:3] == (3, 15, 1)'
python -I verify_lcov.py /private/directory/artifact-manifest.json
python -I -m unittest discover -s tests -p 'test_*.py' -v
```

This exact replay and all seven tests passed with Python **3.15.1** on the
existing free public runner in
[run 50857836774](https://github.com/edithatogo/digitalequity/actions/runs/50857836774),
at head `74f161630f44e906524cfec8cacc4c03862b93b9`, attempt 1, job
`156971402326`. The job used pinned checkout/setup-python actions and the
standard read-only workflow token to retrieve the three unchanged GitHub ZIPs.
Their payloads were never reuploaded. The earlier Python 3.13.5 local check is
preserved as historical preparation, not substituted for this qualification.
The temporary qualification workflow is excluded from the receiving source.

The script accepts only the expected `lcov.info` member, checks every ZIP and
payload SHA-256, rejects duplicate `DA` line numbers and source names, and
reports **both** the source-native `LH/LF` summary and the unique physical
`DA` lines. It does not equate them or modify Codecov warnings or thresholds.
The standalone tests are also local regression checks; their exact suite was
qualified by the hosted run above. Existing protected checks remain separate.
Actual original-data replay ran offline and passed;
input ZIP payloads and private logs were not committed here.

| Original measurement | Hit / total |
| --- | ---: |
| Native LCOV `LH/LF` | 9,921 / 29,797 |
| Physical unique `DA` | 9,803 / 29,255 |
| Summary excess | 118 / 542 |
| Branch coverage | Unavailable (`BRF=BRH=0`) |

Both numbers are valid records **of different reported counting methods**;
their difference does not establish why LLVM emitted the larger summaries.
Function *start*-line collisions do not explain the excess as a simple
correction factor. The same-run LLVM JSON export, merged profiles, instrumented
objects, exact LLVM binaries and effective filters/remapping were not retained
in these artifacts. A new LLVM build is not an authentic substitute. The
historical cause remains **unconfirmed**.

Track 15 stays `in_progress`. Shared integration, historical privacy findings,
natural-schedule acceptance, controlled Conductor commissioning, scientific
source rights and publication remain with their existing owners. This folder
changes no shared file, registry, workflow, gate or scanner disposition.
