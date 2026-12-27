# Evidence retrieval for the synthetic access network

## Question and scope

Can fixed relational joins and exact words retrieve all the evidence
needed for bounded access questions, or does directed traversal add
enough to justify using it for retrieval? This compares two existing
ways to construct evidence from the same two approved Silver tables.
The fixture is small and known to the implementer and reviewers. This
is a preregistered correctness and operating cost check on that fixture.
It cannot measure generalisation, natural language understanding,
real access, individual outcomes, coverage or service availability.

Freeze [32 queries](queries.txt), SHA-256
`65be034fe0527ad4d889abe90caf735a713eb2d1ef535073de63d385ccc87b39`,
before collecting independent answers. The questions are structured.
The first token identifies a question for scoring and must never enter
retrieval. Use exact case-sensitive words and single spaces. No synonyms,
geocoding, type conversions or approximate matches. Every term is
required. Only the four forms below are valid. Decline other requests
with `declined`, no citations and no release or terms fields.

## Reference instructions

Adjudicators must use only the [source](../../../../fixtures/temporal-graph/network.json),
[terms](../../../../fixtures/temporal-graph/terms.txt) and [inventory](../../../../fixtures/temporal-graph/inventory.json)
for facts. Do not run a retrieval implementation or inspect another
answer key. Use all areas and clinics as labelled. The instant `start`
is 12 December 2023 at 14:00 UTC. The instant `change` is 15 December
2023 at 14:00 UTC. Include each start and exclude its end. The
`reference` case leaves the network unchanged. The `north_off` case
removes power from every device tied to the north supply only.

- `path TIME CASE AREA MODE CLINIC` asks for route status. A `road`
  path needs both directed road legs. A `digital` path needs access,
  backhaul and session links, plus the power ties of both tower and
  exchange. Return `no_path` if the route is absent. Otherwise any
  unavailable link or lost power makes it `blocked`. With no failure,
  apply `suppressed` then `unknown` then `available` in that priority.
  Cite all edges of this path, including both power ties for digital,
  even for failed or uncertain routes. A missing path has no edge IDs.
- `access TIME CASE AREA` asks which modes can reach at least one
  clinic. A mode succeeds if any route is available. If a mode has
  no success and at least one unknown or suppressed route, the whole
  answer is `unresolved`. Otherwise answer `both`, `road`, `digital`
  or `neither`. Cite the union of the edges for all four paths,
  including failed and uncertain alternatives.
- `power TIME AREA CLINIC` asks which supplies the digital path
  structurally requires. Give distinct supply node IDs in lexical
  order joined by a plus sign, or `no_path`. Cite every digital path
  edge and its power ties, regardless of availability.
- `lineage FIELD` asks for the `release` (source release ID) or
  `licence` (SPDX identifier). Answer from the inventory and terms.
  These queries have no edge IDs.

Record one line per query as the ID, single-token answer and unique
edge IDs in ascending lexical order, separated by single spaces.
Use a single hyphen when the edge set is empty. Also bind each accepted
answer, including absence, to the common release ID, source digest,
terms digest and licence. These four fields are recorded once in the
review record and must be returned for each accepted answer. No member
of the source table can establish an observed service event.

Three reviewers submit their answers independently. Require unanimity
or document and adjudicate differences against the raw fixture before
the key is frozen. If a material ambiguity survives, suspend the test
and version the question set. Keep earlier submissions. Freeze this
protocol, adjudication record and key in Git before implementing the
retrieval comparison. The earlier route comparison remains a separate
test. Disclose that reviewers of that work have previously seen the
fictional network and its path outcomes.

## Comparison and decision rule

1. Verify the accepted [projection](../../../verification/track-26-20261226/pr1-projection-decision.json)
   and [route receipt](../../../verification/track-26-20261226/pr2-route-decision.json).
   Refuse changed source, terms, projection, rights, unsupported real
   inputs or a missing dependency. No row embeddings, indexing of
   protected records, hosted calls, new databases or network access.
2. Compare fixed DuckDB joins with exact lexical selection against
   directed traversal with the same selection and response rules.
   Use the same 64 possible route cells, edge metadata and provenance.
   Never consult query IDs or expected results during retrieval.
   Capture answers before opening the key for scoring.
3. Score exact answers, complete provenance and exact edge sets per
   question. Report answered coverage among valid questions and all
   refusal outcomes separately. Compute micro precision and recall on
   (question, cited edge) pairs. Empty sets score through exact-set
   agreement. Do not count correct rejections as retrieval successes.
4. Run five paired builds, alternating which method starts. Count loading
   the two verified Parquet tables, starting the DuckDB CLI where used,
   and building a searchable index. Exclude common integrity checks,
   scoring and initial environment setup. Then time 100 warm passes
   over all questions per method, alternating first method. Include
   tokenisation, lookup, provenance and assembly. Record median and
   nearest-rank p95 elapsed times, runtime versions, input and index
   bytes, nonblank method-specific source lines, dependencies, external
   requests and direct fees. Time the same single-host edition without
   a network. Report the CLI process cost and any timing limitations.
   No inference about cloud costs or production throughput.
5. Require 100% correct answers, coverage, lineage, citation precision,
   recall, exact sets and refusals, and byte-identical deterministic
   results on all passes and a second invocation. Timings are excluded
   from identity. Require no new runtime dependency, external call or
   paid service. Local usability limits are five seconds for the
   slowest build and 50 milliseconds at p95 for a warm lookup.
6. Keep SQL and exact words if that baseline passes, regardless of
   sub-threshold speed differences. Select traversal only if it alone
   passes and its improvement is reproducible on the same evidence.
   If neither qualifies, defer. Any rights, provenance or refusal
   failure blocks adoption of that variant. A timing failure needs
   remeasurement on a quiet host before any comparative recommendation.
   The fixed vocabulary supplies no unmet semantic requirement for
   vector, model or hybrid services. Defer those options pending a
   different, independently specified need and separate review.

This decision applies only to lookup on this invented network. It grants
no authority for a serving system or real analysis. Revert the benchmark,
its check and decision as a unit if the corpus or acceptance rule changes.
Retain the earlier qualified projection and both receiving histories.
