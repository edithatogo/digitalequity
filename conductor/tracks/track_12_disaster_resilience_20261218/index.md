# TRACK-12 — Observed disaster and emergency resilience extension

- [Specification](./spec.md)
- [Plan](./plan.md)
- [Metadata](./metadata.json)
- [Master registry](../../tracks.md)
- [Paired hazard and road checks](../../verification/track-12-20261219/README.md)
- [Jasper recovery draft](../../verification/track-12-20261219/restoration/README.md)
- [Integration checks](../../verification/continuation-20261219/native-replays.json)
- [Additional support checks](../../verification/track-12-20261219/support/qualification.json)
- [Jasper service milestones](../../verification/track-12-20261219/service-windows/verification.json)
- [Radar measurement sensitivity](../../verification/track-12-20261219/sensitivity/README.md)
- [Named road reopening](../../verification/track-12-20261219/road-window/verification.json)

## Evidence follow-up

- [Palmerston Highway timeline](../../verification/track-12-20261219/palmerston/verification.json)
- [Electricity exclusions](../../verification/track-12-20261219/power/verification.json)
- [Independent source checks](../../verification/followup-20261219/public-checks.json)

## Healthcare recovery evidence — 20 December 2026

- [Source reconciliation and narrow requests](../../verification/track-12-20261220/README.md)
- [Verification and retained blockers](../../verification/track-12-20261220/qualification.json)

## Original-site disposition — 21 December 2026

- [Separate later edition and narrow follow-up](../../verification/track-12-20261221/README.md)
- [Local qualification and pending independent review](../../verification/track-12-20261221/qualification.json)

## Receiving evidence checked 26 December 2026 UTC

The [original recovery review](../../verification/track-12-20261220/qualification.json)
and [asset review](../../verification/track-12-20261221/qualification.json)
describe the state at the time of each handoff. The final head of
[PR #72](https://github.com/edithatogo/digitalequity/pull/72) was
`3e1654219a6a85423f318824132b39079dedeb43`. It reached main as
[`508c646`](https://github.com/edithatogo/digitalequity/commit/508c646dc747d51d989f499230153d330d66173c)
at 17:58:28 UTC on 21 December. Both trees have the same Git identity,
`17be72a38ddf89d5ae3834992e0a03a9957f33f7`. The reader and its tests
match the two code digests in the later qualification.

Sixteen checks succeeded, including
[continuation](https://github.com/edithatogo/digitalequity/actions/runs/50863112460/job/156989916478),
[contracts](https://github.com/edithatogo/digitalequity/actions/runs/50863111914/job/156990340535)
and [evidence](https://github.com/edithatogo/digitalequity/actions/runs/50863112447/job/156992004573).
[Rust analysis](https://github.com/edithatogo/digitalequity/actions/runs/50863106308/job/156989904099)
finished 35 seconds after merge. Twelve checks were skipped. The
[CodeQL summary](https://github.com/edithatogo/digitalequity/runs/156990202842)
was neutral. This establishes receipt of the code. It does not establish
a disposition for an earlier alert or provide the still missing recovery
times and service coverage.
