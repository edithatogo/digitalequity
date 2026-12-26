# Looking up evidence in a synthetic access network

## Decision on the frozen fixture

Keep fixed SQL joins and exact-word lookup. Directed traversal found the
same answers and evidence. The existing graph comparison remains useful
for testing paths and dependencies. This benchmark did not establish an
unmet need for a graph service, embeddings, hybrid ranking or a hosted
language model.

The [protocol](../conductor/tracks/track_26_graph_projection_and_optional_retrieval_20261223/retrieval/protocol.md)
was committed before three independent reviewers returned their answers.
They used the original invented network. They had seen the earlier path
comparison. They agreed on all [32 answers](../conductor/tracks/track_26_graph_projection_and_optional_retrieval_20261223/retrieval/answers.txt)
and 121 question and edge pairs. The agreed key was frozen at
`144339a6bca036a1b69884eccf25bdbd5a30a31f` before implementing this
comparison. This is a controlled test on familiar inputs. Generalisation,
ambiguity in natural language and production performance remain untested.

## Reproduce

Use the [offline projection setup](temporal-graph.md#replay) in a clean
checkout. The command takes the same trusted executables as that check.
It accepts no source, query or output path. Redirect the receipt to a
fresh external file. The [Silver workflow](../.github/workflows/track21-silver-qualification.yml)
runs this check on synthetic inputs.

```sh
.venv/bin/python --version
.venv/bin/python -I -B tests/verify_track26_lookup.py --offline \
  --dhe target/debug/dhe --duckdb /absolute/path/to/qualified/duckdb
```

The [driver](../tests/verify_track26_lookup.py) rebuilds both verified
tables twice in temporary directories, checks the original receipts
and executes two paired repetitions. Each has five builds per method
and 3,200 timed warm lookups per method. The order alternates. Load
the reference answers only after both repetitions have finished. Compare
the deterministic digest on a second invocation. No analytical records
or query results leave the driver. Only synthetic counts, versions,
digests and timings remain.

## What the comparison measures

The SQL variant uses the fixed [joins](../tools/temporal_routes.sql)
to construct the paths. Traversal uses [directed edges](../tools/temporal_routes.py).
Both build the same [in-memory index](../tools/temporal_lookup.py) of
exact terms. The status of a route, access by mode, supply requirements
and source identity all have explicit response rules. A claim of no
path still needs the full release, source and terms hashes and licence.
A rejected question has no answer evidence. No suppressed value is
inferred.

On two local invocations of the corrected driver at `2cd56db2c85947ece8a73e23af29ec8acfac26c8`,
both variants answered all 26 valid queries, declined the six other requests and returned exactly 121 of
121 citation pairs without additions. All 26 retrieved answers had
the exact edge sets and full provenance. All six refusals omitted
the provenance field and returned no edges. The 21,727 input bytes produced
a 6,215-byte index measured as canonical JSON. Each variant used 62
nonblank method-specific lines under the driver's counting rule.
These counts describe the implementation size only.

| Local measurement | Fixed joins | Directed traversal |
| --- | ---: | ---: |
| Slowest of 20 builds | 117.4 ms | 4.3 ms |
| Largest warm p95 across four repetitions | 2.3 µs | 2.3 µs |
| Direct fees and external requests | 0 | 0 |

Times are rounded up to a tenth. The SQL path starts a new DuckDB CLI
and checks the executable on every build. Traversal runs in the existing
Python process. A review found that earlier timings included shared
integrity checks. Both variants now verify the source before timing and
check the indexed paths and power ties after the clock stops. The common
projection rebuild, scoring and setup are excluded. Repeated file access
can use the operating system cache.
Warm times describe the shared lookup after construction. Neither set
of timings isolates engine performance. No estimate of staff effort,
compute rental, infrastructure or maintenance costs follows.

The first scoring review found that the previous correct-answer count
included six refusals. A system that declined every question now scores
zero correct answers, zero coverage and six correct refusals. The
lineage check also distinguishes a missing field from a null value.
The exact-response count includes valid answers and refusals.

The first timing refusal test showed that slow SQL could trigger a
traversal recommendation. After correction, any timing breach defers
the decision for remeasurement on a quiet host. Incorrect responses
fail verification. If either the scope or source changes, withdraw
this decision and review a new protocol. Revert the lookup, driver,
tests, workflow step and current bindings together. Keep the original
projection, route receipts, question set and key.
