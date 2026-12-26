# A temporal access graph from one synthetic source

This Track 26 test asks whether two access routes could share a
dependency in a hypothetical network. The experiment starts with an
[invented six-day network](../fixtures/temporal-graph/network.json).
The labels, power dependencies, route and consultation links have no
real-world identity. No coordinates, customers or restricted records
enter this example. No observed outage or coverage follows.

## Contract 0.1.0-draft

The [Rust catalogue](./medallion.md) validates a pinned inventory, source
and terms before projection. It checks one acquired synthetic asset with
permitted use. It does not admit this projection as a registered native
analysis run. The [builder](../tools/temporal_graph.py) writes two
rebuildable Silver Parquet tables and a checksum manifest outside Git.
Changing the source, geography, rights, clock or scope requires another
reviewed edition. No new catalogue tier or persistent service is involved.

| Field | Interpretation |
| --- | --- |
| `id` | Stable within a release. Node keys have a type prefix. Edge IDs distinguish observations of the same relation. |
| `valid_from`, `valid_to` | Non-null UTC timestamps at microsecond precision. Include start and exclude end. Inputs have whole seconds. |
| `native_geography`, `vintage` | Only `synthetic_zone`, `fixture-v1`. No spatial join or reassignment. |
| `source_release_id`, `source_sha256`, `terms_sha256`, `licence` | Provenance on every row. The inventory hash covers the whole receipt and attribution. |
| `status`, `evidence_class` | Available and unavailable are modelled scenarios. Unknown and suppressed carry unknown evidence. |
| Nodes add `type`, `zone` | The type must match the key. All nodes are illustrative and valid for the entire window. |
| Edges add `source`, `target`, `relation` | Directed references to existing, distinct nodes. No unverified lengths, capacities, probabilities or costs. |
| Edges add `method`, `uncertainty` | A fixture declaration, tagged as assumed, unknown or suppressed. |

All fields other than the two timestamps are non-null UTF-8 strings.
Nodes sort by ID and edges by observation ID. An area can reach a road
junction, and a junction can reach a clinic. A remote path follows an
access link to a tower, backhaul to an exchange and a session to a clinic.
A `requires_power` edge points from a tower or exchange to its supply.
It is a constraint on a path, never a route to a clinic.

Every observation must fit inside both endpoints' common validity. Within
one directed relation, adjacent intervals are valid and overlaps fail.
The eastern road's two observations meet at 14:00 UTC on 15 December 2023.
The second is unavailable. An unknown or suppressed link cannot be treated
as measured absence or success. All identities here are public test labels.
The withheld status exercises missingness handling without any actual
suppressed value. Real, inferred, operationally sensitive, ILOC, IARE and
licence-restricted inputs are outside this allow-list. Never relabel an
observed or derived network to use this route.

## Replay

Use the repository Python with the locked outcomes dependencies and the
DuckDB 2.0.1 Linux x86-64 CLI from the existing native qualification
runtime. From a clean checkout, choose a fresh external directory.

```sh
set -eu
test "$(.venv/bin/python --version)" = "Python 3.15.1"
cargo build --locked --offline --features tabular --bin dhe
.venv/bin/python -I -B tests/test_temporal_graph.py
.venv/bin/python -I -B tools/temporal_graph.py --offline \
  --dhe target/debug/dhe --duckdb "$(command -v duckdb)" \
  --output /external/fresh-graph
.venv/bin/python -I -B tests/verify_track26_projection.py --offline \
  --dhe target/debug/dhe --duckdb "$(command -v duckdb)"
```

Each pass snapshots and verifies the original Bronze fixture, validates
the records and reads every written value back with both PyArrow 27.0.0
and DuckDB. The verifier requires identical files across two executions,
a fixed digest for each table, 15 nodes and 24 observations. Only the
manifest is the completion marker. A partial directory is failed evidence.
Use a new directory on retry. The [Silver workflow](../.github/workflows/track21-silver-qualification.yml)
retains the comparison receipt and no graph files.

The projection is a software test. Analysis, transfer, publication and
community governance have separate gates. To withdraw this edition,
revert the graph fixture, builder, verifier, focused tests and workflow
step together. The canonical assets and previous catalogue decisions
are independent.
