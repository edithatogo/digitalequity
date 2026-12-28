# Source checks from 26 and 27 December 2026

Of 64 original GitHub Actions jobs, **11 passed and 53 failed**.
Four failed jobs ran a second time. All four failed again. The
68 attempts have distinct archive IDs and a combined compressed size
of 63,873 bytes. These are small evidence archives. Their size says
nothing about the volume of data a publisher makes available.

## What passed?

Three telecom checks covered ACMA terms and format and registered
Ookla versions. Four checked fixed ADII and workforce references.
Two checked agreement between readers of a later Wujal Wujal record.
Two reproduced a diagnostic on a refused Sentinel guide response.
Neither a successful diagnostic nor a later record resolves historical
service or the suitability of an input for analysis.

## Find a first attempt

Each link opens the original decision or job inventory. The
[index](index.json) gives the location of the record in that file,
the run ID, original checkout and compressed archive size.
The table counts jobs. Two checks of the same documents count twice.

| Reviewed scope | First attempts | Passed | Failed |
| --- | ---: | ---: | ---: |
| [First health, equity and archive recovery checks](../public-replay-20261226/actions.json) | 5 | 0 | 5 |
| [Five original source packets](../packet-checks-20261226/actions.json) | 5 | 0 | 5 |
| [ACMA terms and format, Ookla version records](../track22-telecom-20261226/registration.json) | 3 | 3 | 0 |
| [Queensland Census](../census-preflight-20261226/attempts.json) | 2 | 0 | 2 |
| [Eight fixed source screens](../track22-source-rechecks-20261226/preflights.json) | 16 | 0 | 16 |
| [Australian Digital Inclusion Index references](../track22-adii-references-20261226/decision.json) | 2 | 2 | 0 |
| [Emergency department quarter labels](../track22-ed-labels-20261226/decision.json) | 2 | 0 | 2 |
| [Emergency department file identities](../track22-ed-files-20261226/decision.json) | 2 | 0 | 2 |
| [Emergency department layouts](../track22-ed-layouts-20261227/decision.json) | 2 | 0 | 2 |
| [Health Workforce Data references](../track22-workforce-20261227/decision.json) | 2 | 2 | 0 |
| [Emergency department publication months](../track22-ed-comparison-20261227/decision.json) | 2 | 0 | 2 |
| [Jasper annual health reports](../track12-annual-checks-20261227/decision.json) | 2 | 0 | 2 |
| [Dated ACMA links](../track22-radio-editions-20261227/decision.json) | 2 | 0 | 2 |
| [SEIFA workbook and SA2 example](../track22-seifa-sa2-20261227/decision.json) | 2 | 0 | 2 |
| [Hospital workforce sources](../track09-hospital-references-20261227/decision.json) | 2 | 0 | 2 |
| [RFDS Queensland summary references](../track22-rfds-references-20261227/decision.json) | 2 | 0 | 2 |
| [Sentinel water guide](../track22-sentinel-guide-20261227/decision.json) | 2 | 0 | 2 |
| [Two readers for a later Wujal Wujal record](../track12-asset-reader-20261227/decision.json) | 2 | 2 | 0 |
| [Diagnostic comparison of the refused guide](../track22-sentinel-readback-20261227/decision.json) | 2 | 2 | 0 |
| [Jasper catalogue and 2023–24 report](../track12-catalogue-review-20261227/decision.json) | 2 | 0 | 2 |
| [AIHW health archive availability](../track25-observation-selection-20261227/intake-repeat.json) | 1 | 0 | 1 |
| [Measuring Broadband Australia catalogue](../track21-broadband-reference-20261227/decision.json) | 2 | 0 | 2 |

## Why the retries stay separate

The [four later attempts](../source-and-table-checks-20261228/README.md)
reused the original workflow runs for the Queensland Census, Ergon,
carrier site records and ABS geography. Each has its own job and archive.
The latest run summary alone would obscure the first failure. Keep
the original receipt hashes.

The first receiving record predates local inspection of the four new
ZIPs. On 28 December UTC a separate readback checked the sizes and
SHA-256 of all 68 evidence archives and their single `receipt.json`
members. All 64 first receipts matched the earlier hashes. For each
second receipt the only byte change was the attempt string from
`"1"` to `"2"`. The two receipts describe the same failure.

| Second attempt | HTTP 503 | Request deadline |
| --- | ---: | ---: |
| Queensland Census | 1 | 0 |
| Ergon reliability | 0 | 3 |
| Carrier site editions | 8 | 0 |
| ABS geography | 5 | 0 |

The totals count requests within the four repeats. They give no cause
for the service responses or timeouts. Both attempts used the original
producer. Each receipt records zero uploaded bytes, no analytical
admission and no publication authorisation.

## How to check the index

This is a dated inventory. It covers only manual runs of
[`publish-hf.yml`](../../../.github/workflows/publish-hf.yml) on
`main` in this repository, from 26 December 08:00:35 to
27 December 09:58:04 UTC by creation time. It excludes pull requests,
scheduled runs and other workflows. The four retries occurred later.

For the first attempt of each run, the readback compared GitHub's
job record with the linked decision, the archive metadata and the
upload log. It checked the original checkout, job result, archive
name, ID, size and SHA-256. The five packet records omit the checkout.
For these, GitHub's job and archive records and the logged checkout
supply it. Across all 64 first attempts there were 38 distinct commits.
The archive check used only the existing verification receipts. It did
not retrieve publisher data or send new requests.

The [offline check](../../../tests/test_source_readiness.py) reconstructs
the inventory from 22 first-attempt records and the later retry record.
It reads repository metadata only. From the repository root run

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_source_readiness.py ArchiveCoverageTests -v
```

Each entry in the combined calculation contains the run number, attempt,
checkout, job number, conclusion, archive ID, compressed size, archive
SHA-256 and receipt SHA-256 for that attempt.
Sort by run number and attempt, encode the array of arrays as compact
UTF-8 JSON followed by one LF and compare its SHA-256 with
`totals.attempts_sha256` in the index. The four later receipt identities
appear under `second_attempt_readback`.

The [historical inventory](../archive-inventory-20261226/README.md)
still describes its original snapshot. This index leaves all source,
rights, CARE, geographical, analytical and publication decisions in
place. Record later evidence separately.
