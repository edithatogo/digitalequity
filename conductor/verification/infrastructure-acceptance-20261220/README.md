# Infrastructure acceptance follow-through — 20 December 2026

The [source binding](source-binding.json) advances current adapters and harness
registrations from PR52 head 742bfb5 while retaining the original medallion,
producer-adoption and shared-runtime receipts byte-for-byte. Historical source
is checked at its qualified receiving revision; every current file in the new
closed inventory is checked against current bytes, without historical fallback.

The [hosted software qualification](hosted-qualification-c850.json) passed all
28 required contracts checks, including 13 adapter unit cases and seven actual
Rust-to-Python CLI cases containing 20 decisions. It belongs to GitHub checkout
338a134 and tree 15f34e, from feature head c850522. The independently captured
build-receipt digest matched the downloaded package, and the existing package
verifier accepted its complete source and receipt bindings. That verifier did
not execute the binary; the hosted CLI tests and later native profiles did.
Both earlier local code-generation attempts were killed during jsonschema
compilation and remain recorded as failures. Later heads require their own
receiving observations.

The [later integrated hosted qualification](hosted-qualification-03dc.json)
passed the same 28 contracts checks on GitHub checkout 2ba114a / tree fc2405ca,
including all 13 adapter unit cases and seven CLI cases / 20 decisions. Both
platform builds and their three refusal cases also passed on that exact source.
Its independently anchored package verification passed. Native-family results
remain attached to their frozen binary; these later software checks do not
relabel them or establish receiving-main acceptance.

The [integrated Time qualification](hosted-qualification-865.json) passed
all 26 commands and 28 required checks on GitHub checkout eaaf387 / tree
93f0768, from head 8655079. It includes 271 Rust library tests, eight temporal
boundary groups, 13 adapter unit tests and seven actual Rust-to-Python cases
containing 20 decisions. Both platform builds and their three structured
refusals name this same source. The independently captured build-receipt
digest matched the retained package and its complete source bindings passed
verification. Actual native-family execution uses this new binary and keeps
its results separate from the earlier frozen packages below.

The newly received 338a134 Linux binary passed all eight OSRM native cases.
The earlier d977b5a binary separately passed the complete outcomes workflow:
25 import, 17 analysis and 27 report cases, followed by catalogue qualification.
Those earlier-binary observations are not transferred to the new binary. Care,
corridor, disaster, indoor and outcomes have explicit native producer and
medallion lineage profiles; each actual result remains separate. Hosted macOS
and Windows builds both passed three structured refusal cases on the initial
feature source. Successful refusals do not qualify native spatial execution.

[Operational evidence](../operational-acceptance-20261220/) retains the native
main ruleset readback and the failed controlled controller attempt. The ruleset
is active with eleven required GitHub Actions checks and no bypass actors.
Public observation cannot see the bypass list. The model process failed during
initialisation on a read-only filesystem before implementation or fresh review.
Its original charged attempt is held, and the persistent hosted switch remains
disabled. Neither scheduled maintenance workflow has yet supplied a natural
scheduled run. The expected next runs are 21 December at 05:23/05:47 Brisbane.

PR52 reception still requires its historical privacy review and the enforced
checks. Source, research, empirical qualification and publication holds are
unchanged. A source binding or passing synthetic test does not close them.
