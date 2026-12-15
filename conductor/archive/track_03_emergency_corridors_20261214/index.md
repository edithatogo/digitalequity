# TRACK-03 — Emergency road corridors and acute-care vulnerability

**Status:** [x] All four bounded slices and final review verified complete. Source `e8bc478` passes 19 native report checks and the complete six-scenario public report. Reviewed, archived and received through PR #13. The dated receiving record confirms the merge tree and successful receiving CI.

The bounded workflow imports the qualified Cairns Region/2025 crash response, joins selected physical road corridors using native geometry and a pinned local OSRM graph, and reports source-specific crash burden, reception support and modelled ground access separately. Missing carrier evidence remains unknown. No emergency-call success, clinical readiness, response-time or national completeness claim is made.

- [Specification and implemented schema](./spec.md)
- [Four-slice plan and final gates](./plan.md)
- [Metadata](./metadata.json)
- [Source-specific follow-ons](./follow-ons.md)
- [P1 contracts](../../verification/track-03/p1-contracts.json)
- [P2 bounded import](../../verification/track-03/p2-crash-import.json)
- [P3 native analysis](../../verification/track-03/p3-corridor-analysis.json)
- [Capability review correction](../../verification/track-03/p3-capability-review-fix.json)
- [P4 acceptance receipt](../../verification/track-03/p4-corridor-report.json)
- [Final native report checks](../../verification/track-03/p4-report-native.json)
- [Six-scenario public report](../../verification/track-03/p4-six-scenario-report.json)
- [Final review](../../../docs/reviews/track-03-archive-review.md)
- [Master registry](../../tracks.md)

The owned tables are `crash_event`, `corridor_risk` and nonspatial `corridor_area_allocation`. Completed TRACK-00 and TRACK-02-PR-2 dependencies retain their original receipt identities. Track 04 is not a prerequisite. The completed execution and archive retain their original receipts; [dated receiving delivery](../../verification/track-03-delivery-20261215.json) records the later repository delivery.

## Archive lifecycle

Reviewed and archived on 15 December 2026. All four execution slices remain completed. See the [completion receipt](../../verification/track-03-completion.json) and [relocation record](../../verification/track-03-archive-relocation.json). Receiving repository delivery is verified separately in the [15 December delivery receipt](../../verification/track-03-delivery-20261215.json): PR #13 merged at `ad717cebaa5348c7cd5b5e68da942839de62c6ec`, tree `a6f6deb2b74883c07f3081bd7a9b4bb5cb9b697c`; receiving contracts job `152388149271` in run `49500119436` succeeded. This does not replace the native scientific/run receipts.
