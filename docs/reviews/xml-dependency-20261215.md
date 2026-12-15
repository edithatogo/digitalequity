# XML parser dependency review — 15 December 2026

During repository handoff, [Renovate onboarding PR 1](https://github.com/edithatogo/digitalequity/pull/1)
identified a security update for the existing OSM XML dependency. The local
lockfile used `quick-xml` 0.38.4. This review checked the actual call site and the
primary RustSec advisories rather than treating the bot label as proof of reachability.

## Finding and correction

[`RUSTSEC-2026-0194`](https://rustsec.org/advisories/RUSTSEC-2026-0194.html)
describes quadratic duplicate-attribute checking. `src/route.rs` uses a plain
`Reader` and iterates `BytesStart::attributes()` with checks enabled, so the
affected path was present. The offline runner and 20 MB OSM input bound limit
exposure but do not remove the algorithmic cost of a large tag.

The dependency is now pinned to **0.41.0**, the advisory's patched boundary. Only
that package and its checksum changed in the lockfile. Duplicate detection stays
enabled. The deprecated value-decoding call was replaced with the corresponding
XML 1.0 normalization API; no parser safety check was disabled.

[`RUSTSEC-2026-0195`](https://rustsec.org/advisories/RUSTSEC-2026-0195.html)
concerns namespace-resolver allocation. The project does not use `NsReader` or a
namespace resolver, so that specific path was not reachable from this call site.
The same dependency update nevertheless includes the upstream correction.

## Verification scope

A focused parser regression admits a valid synthetic OSM source with 2,048
ordinary root attributes and rejects a duplicate after that large attribute set.
It checks that switching to the patched package preserves duplicate detection;
it makes no machine-dependent timing or resource-exhaustion claim. Existing
routing fixtures retain topology, direction, closure and turn-restriction checks.

The final completion receipt records the patched build, native routing
qualification and renewed connectivity acceptance. Earlier receipts against
`quick-xml` 0.38.4 remain historical evidence and are not presented as acceptance
of the patched binary. This bounded correction does not merge the unrelated
Renovate onboarding/configuration PR or change repository protection.
