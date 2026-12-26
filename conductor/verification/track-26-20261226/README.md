# Access network and evidence retrieval

The [first decision](pr1-projection-decision.json) accepts a rebuildable
Silver projection of 15 nodes and 24 directed edges. The [second](pr2-route-decision.json)
accepts 64 path outcomes on that same invented network. The
[third](pr3-lookup-decision.json) retains fixed SQL and exact words for
the benchmark. No graph database, embeddings, language model or serving
system is required. These results say nothing about measured access in
Australia. They cannot clear a scientific, licensing, CARE or publication hold.

## Evidence for the decision

[PR #182](https://github.com/edithatogo/digitalequity/pull/182)
received the [questions and scoring protocol](../../tracks/track_26_graph_projection_and_optional_retrieval_20261223/retrieval/protocol.md)
and three independent adjudications. The questions were frozen at
`d7750b4` and the agreed answer key at `144339a`. The reviewers had seen
the underlying synthetic network. This checks the fixed vocabulary
and gives no estimate of how well either method would generalise.

[PR #183](https://github.com/edithatogo/digitalequity/pull/183)
added the [comparison](../../../docs/temporal-lookup.md). It checked all 32
responses on two local invocations and a [hosted invocation](https://github.com/edithatogo/digitalequity/actions/runs/51974111680/job/160695455036).
Each invocation rebuilt the same input twice. Each method made ten
timed builds and 6,400 timed lookups per invocation.

| Per method, per repetition | SQL and exact words | Directed traversal and exact words |
| --- | ---: | ---: |
| Valid questions answered correctly, with complete lineage | 26/26 | 26/26 |
| Requests declined without citations or provenance | 6/6 | 6/6 |
| Correct question and edge pairs, returned and expected | 121/121 | 121/121 |
| Additional or missing pairs | 0 | 0 |
| Direct fees, external requests and new dependencies | 0 | 0 |

The maximum hosted build took 114.8 ms with SQL and 3.4 ms with
traversal, rounded up to a tenth. The largest warm p95 was below
5 µs for each method. Both met the five-second build and 50 ms warm
p95 limits. SQL incurs command startup and an executable integrity
check. Traversal runs in the existing process. This is a comparison
of the two implemented paths on a small fixture, without a claim
about engine speed. The preregistered rule prefers SQL if it passes.

The initial scoring check credited six correct refusals as retrieved
answers. A null lineage field could pass a rule requiring absence.
The build timer also included common checks. The revised tests cover
all three issues. The earlier path comparison retains both failed
checks from [#173](https://github.com/edithatogo/digitalequity/pull/173)
and the late evidence result on [#174](https://github.com/edithatogo/digitalequity/pull/174).
Their history and the outstanding standards review are unchanged.

## Replay and withdrawal

Follow the [offline commands](../../../docs/temporal-lookup.md#reproduce)
at the reviewed revision. Compare the deterministic digest, the 6,215-byte
index digest and the response digest for the two methods. Check the 21,727
input bytes against the two Parquet file identities in the earlier decisions.
The Actions checkout has the same tree as the reviewed head. Its temporary
merge revision changes the manifest digest. The local default build and
the hosted tabular build also have different binary hashes. The receipt
records each revision, binary and report hash separately. Timings vary.

The [acceptance record](pr3-lookup-decision.json) names both panels,
required jobs, timestamps, local evidence and hosted archive. All 11 required
jobs succeeded before merge on both #182 and #183.

This completes Track 26 for its synthetic scope. Track 23 retains
responsibility for percolation and decisions under uncertainty. If
any pinned input or decision rule changes, reopen the affected slice,
withdraw its decision and repeat the comparison. Keep the prior history.
