# Competing clocks, conditional decisions and provider manifests

[Receiving record](checks.json) · [Track 20 plan](../../tracks/track_20_upstream_ecosystem_cutover_20261223/plan.md)

## What the comparisons establish

**Timing.** A pause freezes exposure in the
[fixed competing-clock example](../../../docs/kairos-risk-clocks.md).
An independent counter advanced active age one tick at a time. In
3,840 scenarios, the first cause was observed 1,532 times and the
second 1,468 times. The remaining 840 cases were censored. We checked
the winner, the time and the next prediction after the dispatch.
There were 320 observed ties. The first threshold fell on the
deadline in 370 cases. One or both potential threshold times were
at the deadline in 750 cases. Of the 1,920 paused cases, 1,660 would
have had an event without a pause. The pause moved 320 of those
events past the deadline, leaving 1,340 observable.
None of these counts estimates an
Australian outage rate or identifies an activation date.

**Sensitivity.** In [the conditional test](../../../docs/conditional-sensitivity.md)
the 220 grids contain 35,420 individual decisions. Reconstructing the
normalised contrasts using their full covariance matrix reproduced
the scalar calculation at every point. Of the 220 masks, 102 have
two disjoint ranges. In 56 of those cases an outer interval would
have hidden exclusion of zero. The two empty grids and two grids
touching the search boundary remain distinct. The conservative
local procedure and conditional rule differ at 4,208 points. This
describes two methods and their assumptions. Empirical coverage
and a preference between the methods remain unassessed.

**Messages.** The [manifest comparison](../../../docs/provider-manifests.md)
checked 75 example headers across the 20 registered local schemas.
The examples include seven unheld inputs, all synthetic. The
other-schema comparisons rejected 1,425 mismatches, deletion tests
rejected 1,000 incomplete headers and 523 changed-field tests failed
as required. These counts concern JSON shape. Each provider still
has to validate its IPC bytes, source bindings and domain decisions.
External provider file contracts and native APIs retain their
individual checks.

## Receiving revisions and job records

Each candidate passed three independent reviews. The signed merge
tree matched the tested candidate. The numbers below link to the
contract, continuation and estimator jobs for each receiving tree.
Required checks are included in the successful total.

| PR | Merge | Contracts | Continuation | Estimator | Required | Passed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [#305](https://github.com/edithatogo/digitalequity/pull/305) | [`3ba9808746dd`](https://github.com/edithatogo/digitalequity/commit/3ba9808746ddf4aebb36b415ea589beb8c1206d5) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52195476430/job/161404802528) | [93](https://github.com/edithatogo/digitalequity/actions/runs/52195476603/job/161404803119) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52195476309/job/161404803075) | 11 | 28 |
| [#306](https://github.com/edithatogo/digitalequity/pull/306) | [`5bd152efefdc`](https://github.com/edithatogo/digitalequity/commit/5bd152efefdc94279e085d28344e11607e3f7ea9) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52197070736/job/161409927529) | [93](https://github.com/edithatogo/digitalequity/actions/runs/52197071084/job/161409928952) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52197070729/job/161409927674) | 11 | 28 |
| [#307](https://github.com/edithatogo/digitalequity/pull/307) | [`b0a282fc6b7b`](https://github.com/edithatogo/digitalequity/commit/b0a282fc6b7b268a4009e4af5dbc7685cca1f71a) | [27](https://github.com/edithatogo/digitalequity/actions/runs/52198757054/job/161415408463) | [93](https://github.com/edithatogo/digitalequity/actions/runs/52198757486/job/161415411563) | [7](https://github.com/edithatogo/digitalequity/actions/runs/52198756987/job/161415408018) | 11 | 28 |

The reconstructed receipts use the measured message or provider
digests, committed sources and independent calculations described
above. The three hosted ZIPs matched their published sizes and SHA-256
digests. Each extracted JSON file matched the independent reconstruction
and the output of an offline replay from the tested merge checkout.

On 28 December UTC, the three PR descriptions received dated
corrections after merge. A stale pending sentence had survived the
panel update. The checks, receipts, panel decisions and source trees
are unchanged. The job completion times precede each merge.

| Job | Source bindings | Receipt bytes |
| --- | ---: | ---: |
| [#305 · 161404802870](https://github.com/edithatogo/digitalequity/actions/runs/52195476428/job/161404802870) | 8 | 1,971 |
| [#306 · 161409927531](https://github.com/edithatogo/digitalequity/actions/runs/52197070779/job/161409927531) | 8 | 2,786 |
| [#307 · 161415407881](https://github.com/edithatogo/digitalequity/actions/runs/52198756957/job/161415407881) | 24 | 3,473 |

## Earlier attempts

Job [161396378004](https://github.com/edithatogo/digitalequity/actions/runs/52192837266/job/161396378004)
passed.
The superseded guide used 320 for all paused runs that would have had an
event and left the deadline diagnostic ambiguous. The corrected guide
identifies 320 events moved past the cutoff among 1,660 otherwise observable
events. The first event falls at the deadline in 370 cases. At least one
potential threshold falls there in 750. The wording correction did not
change the model. The new candidate also received the intervening dependency
updates from #263 and #264. It repeated the comparisons on that new base.
The numerical fingerprints were unchanged.

## Remaining decisions

Keep the shared bounded-treatment implementation and general
integerisation decision open. This record changes no default
calculation. It grants no model retirement, source admission,
empirical or economic estimate, CARE approval or publication right.
