# Checking a provider message before interpreting its bytes

A valid header for one comparison must not be accepted as the header
for another. The [schema test](../tests/test_track20_manifests.py)
exercises that requirement across the registered local exchanges.
It reads the committed schemas in `frontier` and `tests/interop`
and checks the file hashes and the
[provider workflow](../.github/workflows/track20-dapane-discount-receiving.yml)
paths. A new local provider schema requires a reviewed example and
an updated inventory.

## Inventory

Each name below is the file stem before `.schema.json`. All messages
use JSON Schema 2020-12. The table counts distinct example headers,
including request and response where applicable. The file and stream
columns both refer to Apache Arrow IPC.

| Local schemas | Examples | IPC | What the reader checks |
| --- | ---: | --- | --- |
| `dapane-exchange` | 6 | Stream | [Three monetary operations](../frontier/dapane_exchange.py) and the binary digest |
| `innovate-exchange` | 8 | Stream | [Four methods](../frontier/innovate_exchange.py) and typed numerical columns |
| `paignia-exchange` | 6 | Stream | [Enclosure, optimisation and annotation](../frontier/paignia_exchange.py) with both provider revisions |
| `sequential-exchange` | 4 | Stream | [Two decision designs](../frontier/sequential_exchange.py) with different row counts |
| `voiage-exchange` | 8 | Stream | [Four valuation methods](../frontier/voiage_provider.py) and request binding |
| `bounds`, `bounds-known`, `flci` | 6 | File | [Three different sensitivity calculations](../tests/verify_track20_bounds.py) |
| `conditional` | 2 | Stream | [Conditional decisions](conditional-sensitivity.md) at every grid point |
| `cohort` | 2 | File | [Held and unheld counts](../tests/verify_track20_cohort.py) for the same synthetic layout |
| `households` | 16 | Stream | [Six Populate and two Syspop operations](../tests/interop/households.py) with distinct pins |
| `draws` | 1 | File | [Unheld weight pairs](../tests/verify_track20_draws.py) in draw order |
| `diary` | 1 | Stream | [One fixed unheld diary](../tests/interop/diary.rs) |
| `occupancy` | 4 | Stream | [Four fixed sets of cells](../tests/verify_track20_occupancy.py) bound by seed and input hash |
| `dispatch` | 2 | Stream | [Event log and unpriced usage](../tests/interop/dispatch.py) |
| `risk-clocks` | 1 | Stream | [Competing events and cutoffs](kairos-risk-clocks.md) |
| `schedules` | 2 | Stream | [Inserted events and dispatch order](kairos-schedules.md) |
| `mars`, `mars-fit`, `mars-study04` | 6 | File | [Prediction, model fitting and held-out diagnostics](../tests/verify_track20_mars.py) |

The two [upstream file contracts](../tests/interop/shared_cohort.py)
for a held cohort and agent population have a separate readback.
They use the schemas from the pinned provider repositories. Their
file hashes, native result digests and absence of a generated diary
are checked there. They are outside the 20 local schema files above.

## What a pass establishes

The test fills fixed fields from each reviewed schema. It varies the
operation, direction, output, provider, seed, design and hold when
the schema allows them. It uses placeholder digests for unconstrained
hash fields. These examples test shape only. A separate index binds
the 75 combinations and checks their distinct identities. The
rejection expectations are as follows.

| Change | Required refusals |
| --- | ---: |
| Present a header to each of the 19 other schemas | 1,425 |
| Remove one field at a time on each branch | 1,000 |
| Change one identity field, flag or decision | 523 |

The last row covers the version, IPC digest, layer, evidence class,
promotion flag and publication decision. It includes 450 changes to
those fields and 73 reversals of a fixed hold.
Both hold values are valid for the two cohort headers.
Of the 75 examples, 20 are Silver, 55 are Gold and 68 are held.
The seven unheld examples are one cohort, one diary, one draw
message and four occupancy inputs. They permit only the specified
synthetic step. The downstream event and usage messages are held.
No header authorises publication. A Bronze label on these derived
messages is an error.

The shape tests cannot establish that the Arrow bytes match a hash
or that a method is correct. For that, rerun the seven provider jobs,
including the negative cases in the individual consumers. Those jobs
also separate local Arrow bridges from the providers' own native CLI
and extension APIs. Earlier JSON comparators remain controls. This
test makes no claim that an upstream CLI changed its external format.

## Replay

Use the consumer environment from the [bounds check](moderndid-bounds.md#reproduce-the-comparison)
and run from a committed checkout. Keep the output outside Git.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/test_track20_manifests.py --receipt
```

The receipt binds the 20 schemas, test, workflow, recorder and current
source inventory. The complete synthetic comparisons, pending shared
provider work, empirical gates, CARE and rights review remain separate.
