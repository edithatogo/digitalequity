# Project Context — Australian Digital Health Equity

Status: **TRACK-00–03 reviewed and archived; TRACK-04 in progress; TRACK-05–06 planned**. Original source delivery was received through [PR #2](https://github.com/edithatogo/digitalequity/pull/2). The current review/archive and Track 02 delivery is the ordered PR #4–8 stack, ending with [PR #8](https://github.com/edithatogo/digitalequity/pull/8). Status date: 15 December 2026, Australia/Brisbane.

## Definition

- [Product Definition](./product.md)
- [Product Guidelines](./product-guidelines.md)
- [Tech Stack](./tech-stack.md)

## Workflow

- [Workflow and review gate](./workflow.md)
- [Code Style Guides](./code_styleguides/)

## Architecture review

- [Executive review and decisions](./architecture-review.md)
- [Architectural approval record](./architecture-approval.json)
- [Ponytail architecture and dependency graph](./architecture.md)
- [Canonical contract catalogue](./contracts.md)
- [Source register](./sources.md)
- [Machine-readable source register](./sources.json)
- [Stacked PR register](./stacked-prs.md)
- [Machine-readable architecture plan](./architecture-plan.json)
- [Design bootstrap receipt — 14 December snapshot](./bootstrap-receipt.json)

## Implemented foundation

- [Shared contracts 0.1.0](../contracts/0.1.0/README.md)
- [Synthetic fixture explanation](../fixtures/contracts/README.md)
- [Track 00 completion report](../docs/track-00-completion.md)
- [Track 00 review and resolved findings](../docs/reviews/track-00.md)
- [Final Track 00 archive review](../docs/reviews/track-00-archive-review.md)
- [Reviewed foundation acceptance](./verification/track-00-review-closeout.json)
- [XML dependency correction](./verification/track-00-xml-addendum.json)
- [Completion receipt](./verification/track-00-completion.json)
- [Runtime and replay guide](../docs/foundation-runtime.md)
- [Source availability and downstream dependencies](./verification/track-00-source-availability.json)
- [Historical PR-1 verification](./verification/track-00-pr-1.json)

## Implemented connectivity analysis

- [Track 01 completion report](../docs/track-01-completion.md)
- [Owned contracts 0.1.0](../contracts/track-01/0.1.0/README.md)
- [Connectivity runtime and replay guide](../docs/connectivity-runtime.md)
- [Track 01 review](../docs/reviews/track-01.md)
- [Qualification receipt](./verification/track-01-completion.json)
- [Verified repository delivery](./verification/track-01-delivery.json)
- [Remaining source-specific follow-ons](./archive/track_01_coverage_discrepancy_20261214/follow-ons.md)

The first empirical report is qualified for local review only. Broader redistribution remains subject to the recorded ABS source-terms qualification; carrier-specific performance, verified RTT and complete population exposure remain unavailable for the admitted Ookla slice.

## Implemented and archived bounded care access

- [Final Track 02 archive review](../docs/reviews/track-02-archive-review.md)
- [Track 02 completion and scope](../docs/track-02-completion.md)
- [Care runtime and replay guide](../docs/care-runtime.md)
- [Qualified hospital source and downstream handoff](../docs/track-02-sources.md)
- [Owned contracts 0.1.0](../contracts/track-02/0.1.0/README.md)
- [Final qualification receipt](./verification/track-02-completion.json)
- [Frozen real-source sensitivity protocol](./protocols/track-02-fnq-hospital-20261215-v1.json)
- [Separate source and analytical follow-ons](./archive/track_02_care_access_20261214/follow-ons.md)

The first real report is hospital-only, mixed-vintage and restricted to selected origin support. Legacy carrier predictions do not establish standard coverage tiers; all 94 selected residents remain coverage-unknown. Clinical readiness, complete GP/pharmacy access and national prevalence are not established.

## Implemented and archived emergency-corridor analysis

- [Track 03 completion and limits](../docs/track-03-completion.md)
- [Final review and fixes](../docs/reviews/track-03-archive-review.md)
- [Corridor CLI and replay guide](../docs/corridor-runtime.md)
- [Source admission](../docs/track-03-sources.md)
- [Completion receipt](./verification/track-03-completion.json)
- [Separate follow-ons](./archive/track_03_emergency_corridors_20261214/follow-ons.md)

## Tracks

- [Active Tracks Registry](./tracks.md)
- [Active Tracks Directory](./tracks/)
- [Completed Tracks Archive](./archive/index.md)

## Capabilities

- [Pinned Conductor plugin](../skills/conductor/README.md)
- [Conductor setup protocol](../skills/conductor/skills/conductor-setup/SKILL.md)
- [Conductor track protocol](../skills/conductor/skills/conductor-new-track/SKILL.md)

The supplied brief authorises automatic preparation of all seven draft tracks and one final architectural review. It supersedes the upstream skill's repeated setup interviews. The architecture was subsequently approved; see the dated approval record. The installed upstream files are unmodified.
