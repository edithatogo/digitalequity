# Service interruptions and decisions on synthetic examples

[Track 23 PR 3](../../tracks/track_23_frontier_econometric_spatial_decision_methods_20261223/plan.md)
remains active pending Track 22 PR 3. The [verification record](checks.json)
identifies each candidate, test checkout, accepted tree, changed software
hashes, archives and three independent reviews. The first three counts in
each row cover checks within software profiles. The final two columns count
GitHub checks finished before the merge. Successful checks include the
required ones. Skips are excluded. For the two Paignia jobs the primary receipt
identifies the new comparison. A separate hash identifies the earlier
game checks in the same archive.

| PR | Signed merge | Contracts | Continuation | Estimator | Required | Passed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [#287](https://github.com/edithatogo/digitalequity/pull/287) | [`577176975f66`](https://github.com/edithatogo/digitalequity/commit/577176975f669b5eea2d55359c673bbedc2926a3) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52148341130/job/161253183421) | [90](https://github.com/edithatogo/digitalequity/actions/runs/52148341297/job/161253184186) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52148341031/job/161253182894) | 11 | 19 |
| [#288](https://github.com/edithatogo/digitalequity/pull/288) | [`b591f42d75c5`](https://github.com/edithatogo/digitalequity/commit/b591f42d75c518f3a207dfa4bad6dfe84bda7824) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52149218168/job/161255952790) | [91](https://github.com/edithatogo/digitalequity/actions/runs/52149218666/job/161255954418) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52149218192/job/161255952953) | 11 | 19 |
| [#289](https://github.com/edithatogo/digitalequity/pull/289) | [`c3f31c468436`](https://github.com/edithatogo/digitalequity/commit/c3f31c468436d690430ab2e28f5dddc500b068c5) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52150081688/job/161258726622) | [91](https://github.com/edithatogo/digitalequity/actions/runs/52150082111/job/161258728552) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52150081690/job/161258726972) | 11 | 17 |
| [#290](https://github.com/edithatogo/digitalequity/pull/290) | [`6b50c85f7fa5`](https://github.com/edithatogo/digitalequity/commit/6b50c85f7fa55d01174c6b3f976e53798de165a2) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52153192620/job/161268688920) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52153192883/job/161268690386) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52153192617/job/161268689197) | 11 | 19 |
| [#291](https://github.com/edithatogo/digitalequity/pull/291) | [`81fc9f070162`](https://github.com/edithatogo/digitalequity/commit/81fc9f070162756e4c44033728bb4866e69ccb4a) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52155804725/job/161277071331) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52155805120/job/161277072595) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52155804721/job/161277070986) | 11 | 28 |
| [#292](https://github.com/edithatogo/digitalequity/pull/292) | [`a7ebd3c1e0ea`](https://github.com/edithatogo/digitalequity/commit/a7ebd3c1e0ea31aced3048f5f7877e1d02424b80) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52158930208/job/161287014478) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52158930586/job/161287016254) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52158930210/job/161287014255) | 11 | 28 |
| [#293](https://github.com/edithatogo/digitalequity/pull/293) | [`03d5100e41b4`](https://github.com/edithatogo/digitalequity/commit/03d5100e41b4c6e3c49d468515d6ae90d35ce4ba) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52161240810/job/161294436453) | [92](https://github.com/edithatogo/digitalequity/actions/runs/52161241115/job/161294437769) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52161240845/job/161294436565) | 11 | 28 |

## When does a service become unavailable?

The [timed access exercise](../../../docs/timed-access.md) covers two
layouts, three clock readings and failure sets of size zero, one and two.
An independent circuit reproduced all 306 scenarios and 4,896 route
statuses. Of 1,224 area results, 983 had a confirmed path, 76 were
blocked, 52 were unknown and 113 were suppressed. These counts describe
the enumerated cases. They cannot be used as outage probabilities.
The static graph tests covered 1,824 initial conditions on 72 graphs.

[Study 05](../../../docs/jasper-outage-time.md) keeps service hours and
failures paired while varying backup. Each of the 288 comparisons covers
1,231,200 pair-seconds at risk. A second-by-second calculation checked
all comparisons and an additional 500 schedules in both orders.
A separate interval calculation reconstructed the ten totals per
comparison. In the grid-only case with four hours of backup, the two
median bounds on the change in remote loss were −50,943 and −49,137
pair-seconds. Dividing by six pairs and 60 seconds per minute gives
−16,981/120 and −16,379/120 minutes per pair. The 18 sets of summaries
keep interruption of remote service separate from the joint loss of
remote and physical service.

## When is more information worthwhile?

The [sequential tests](../../../docs/sequential-information.md) score
38 policies in each of 48 designs. In 23 designs at least one purchase
beat immediate action. The best fixed plan matched the best adaptive
plan in all 48. In the separate two-state example, waiting to see the
first observation before deciding whether to buy the second raises
the net gain from 259/121 to 314/121.

For the [Paignia examples](../../../docs/credal-information.md),
independent integer enumeration reproduced 1,024 and 42 retained cells.
The four corners per game combine marginal extremes that need not be
jointly feasible. Equal weights are a deliberate scenario assumption.
Both games use invented utility points and charges.

One, Two and Perfect show gross gains from one observation, two observations
and perfect information respectively.

| Game | One | Two | Perfect | Best net gain | Advantage over best fixed plan |
| --- | ---: | ---: | ---: | ---: | ---: |
| Commonwealth and state | 16 | 64 | 88 | 5704/147 | 1760/441 |
| Disclosure | 0 | 29/2 | 139/4 | 0 | 0 |

In the first case, continue after a low signal. In the second, decline
both purchases. Even the best paid policy in that game loses 1088/441.
Independent forward enumeration over 16 equally weighted paths per
game agreed with closed-form branch totals for all 76 policies.
For each state, count its correct first signal three times and its
incorrect first signal once. Let G be the gain over the best immediate
action, C the immediate charge and D the later charge, each summed
over the 16 paths. The net score is (400G − 441C − 420D) / 7,056.
The hosted comparison returns the optimal rules, counts of policies
at each price and the three fixed-prefix summaries for verification.
Each replay used five Dapane prices
for four study schedules and the later payoff. The three fixed
prefixes agree with Voiage before discounting and costs.

The first version of the welfare comparison passed its software checks
with 12 incorrect labels in 16 constructed examples. All three reviews
required changes. The next version still admitted a reported equity
change slightly past the tie threshold under a neutral label. The
third version permitted individually small errors to accumulate
when subtracting the reported changes. The accepted consumer repeats
each subtraction exactly using the transmitted double-precision values.
Independent formulas allow rounding below 10⁻¹² and must give the same
classification. The tests refuse all 64 alternative labels across the
16 cases. Four comparisons give two losses, ten give higher efficiency
with an equity loss and two are neutral.

## Provider checks

[Job 161277071657](https://github.com/edithatogo/digitalequity/actions/runs/52155804731/job/161277071657)
compared the two Paignia and UOGTO enclosures
with the Voiage Rust implementation and the eight paired welfare
responses. For each replay the Rust runner refused 2,183 changed
requests. The reader refused 1,899 changed responses. All 18 changes
to the three numerical columns with valid updated manifests passed
the transport checks and failed the independent utility comparison.
Two earlier builds failed when the compiler could not find dependencies
in separate output directories. The second still omitted procedural
macros. The corrected build uses the library directories reported by
both locked builds. The record retains both failed jobs.

[Job 161287014715](https://github.com/edithatogo/digitalequity/actions/runs/52158930188/job/161287014715)
repeated the comparison and checked study
timing. Its input included the current consumer revision and 23 file
identities. Each of the 17,105 positions in the input was
changed once. The reader refused all changes. The earlier and later
runs agree after excluding only the checkout and source identities.
The first timing job stopped on the price 328/21. The corrected
reader uses the exact numerator and denominator and checks the
separate displayed price. A focused test rejects six altered fields.
A separate reconstruction from 28 source hashes, game results and
the hosted binary and input digests matched the 6,220-byte receipt.

[Job 161294436267](https://github.com/edithatogo/digitalequity/actions/runs/52161240826/job/161294436267)
ran [Study 07](../../../docs/distributional-health.md)
on four invented draws. The two partitions use the same population.
Changing either partition cannot create another set of people. A
protected cell withholds both sets of results. All 24 cell orders
and 192 protected or suppressed variants passed. The calculation
separates transfers, resource use and displaced health.

Of the four combinations of partition and displacement, only the
assigned context example switches from a positive average gain to
a loss at aversion two. Independent weighted arithmetic, geometric
and harmonic means checked 60 paired changes against the job output.
The largest absolute difference was approximately 1.821e-16.
Each replay refused 1,120 changed responses, including 144 changes
by one floating-point step and 16 swaps between different draws
with the same total gain. We rebuilt the 12,361-byte
receipt using the exact text of the checked differences, the 11
source identities and the reported resource and provider hashes.
The SHA-256 agreed with the job output.

## Limits and reproduction

Follow the [software verification guide](../../../docs/verification.md)
and the pinned provider jobs linked above. The native jobs repeat the
checks offline after provisioning. The verification record preserves
the earlier review decisions. Job logs and archive metadata were
checked on GitHub. Local process exhaustion prevented extraction
of the receiving archives here.

All exercises use synthetic inputs. Actual service histories, dependency
links, compatible reliability observations and disclosure decisions
remain prerequisites for real network analysis. The examples supply no
empirical QALYs, intervention prices, cost-effectiveness ratios, causal
effects, CARE approval or publication permission.
