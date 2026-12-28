# Track 15 · Full maintenance diagnostic on 28 December 2026

[The diagnostic record](checks.json) captures the manual full dispatch of
`standards-automation.yml` ([run 52244484769][run]) on `main` at
`ff3095e3cf847f70cbc22b2853d5033561fbd4a7` (PR #326). A manual dispatch
does not satisfy the natural weekly schedule. Operational acceptance
remains on hold.

## Run summary

Thirteen active leaf jobs passed, three jobs were skipped as expected
(`dependency-review`, `conductor / cycle` and `codecov`), two root jobs
failed (`privacy` and `dependency-policy / dependency-policy`) and the
aggregate `evidence` job failed.

- **Archive:** `maintenance-results-52244484769-1` (`18030011441`, `939`
  bytes, ZIP SHA-256
  `2f6064cc00a315e657b8e4e325af1793b0413906690d059a698d8d53566cee81`).
- **Inner member:** `profile.json` (`1,695` bytes, SHA-256
  `9351802954e88a2166d5c7be32da807d6ec57e6b3ddd4296c40ffa0cc764f2ec`).
- **Producer pin:** `44a0142a952b3829d3a6fd3a3cad492c93413879`.

| Job | ID | Result |
| --- | --- | --- |
| `lock-inventory` | `161561281700` | success |
| `intake` | `161561282036` | success |
| `zizmor` | `161561282040` | success |
| `conductor / configuration` | `161561282058` | success |
| `mutation` | `161561282066` | success |
| `coverage` | `161561282115` | success |
| `privacy` | `161561282166` | failure |
| `community` | `161561282197` | success |
| `opengrep / OpenGrep SAST (Python)` | `161561282201` | success |
| `policy` | `161561282240` | success |
| `universal-health` | `161561282266` | success |
| `alint` | `161561282415` | success |
| `dependency-policy / dependency-policy` | `161561282462` | failure |
| `conflicts / reconcile` | `161561282596` | success |
| `scorecard` | `161561282937` | success |
| `dependency-review` | `161561283751` | skipped |
| `conductor / cycle` | `161561400740` | skipped |
| `evidence` | `161562411929` | failure |
| `codecov` | `161562413430` | skipped |

Following PR #309 and PRs #319 through #324, `universal-health` passed
on hosted `main` for the first time in this sequence. It scanned `304`
Markdown files (`75` immutable excluded) with zero issues, verified
`1,647` spelling paths (`6` binary and `3` config bodies excluded) and
checked `4,131` offline links (`2,640` OK, `0` errors, `1,491` excluded).

## Exact privacy finding provenance

The [earlier readback](../operational-readback-20261228/README.md#privacy-review)
inspected lines `47`, `48`, `60` and `99` at `cd2551b8a409` because the
redacted hosted log omitted commit hashes. A local replay using
checksum-verified Gitleaks `8.30.1` across the complete multi-branch
history reproduced all `44` detections (`40` reviewed, `4` unreviewed
`generic-api-key` findings) in
`conductor/verification/maintenance-repair-20261220/track15-current-source.json`.

Each value is the lowercase SHA-256 checksum of a committed project file
in that same commit. Only the SHA-256 fingerprint of the matched string
(`value_sha256`) is recorded below. Raw matched text is omitted.

Each entry lists the commit, inventory line, `value_sha256`, referenced file,
size and Git blob object.

- Commit `d29d15d2bdbd594cd8de81b772d0e4568ff8fb6c`, line `47`
  - `value_sha256`:
    `b7fb12f0ded609b4b49ae94530d146e2bb04c2edd4c1bb0e330f2d12191e5319`
  - File: `tools/access_routes.py` (`6,287` bytes, blob
    `429a3b349ed99ca36cb08718dd63a6047dd8f4a2`)
- Commit `d29d15d2bdbd594cd8de81b772d0e4568ff8fb6c`, line `48`
  - `value_sha256`:
    `e590ede1912b2142c4fa29c3b9fce4236a099eef6e790ca007317e8bf6f03085`
  - File: `tools/access_routes.sql` (`2,517` bytes, blob
    `0996bc776a51ad3e4431e3cfcf45dfff1b3164c5`)
- Commit `ad00cc0aac654913a3fb7a36098de4928f29a2eb`, line `60`
  - `value_sha256`:
    `fd3c09ed1dd7c361728c00f6dd99c406b9b8268179e0f1b14469f6b073a08259`
  - File: `tests/test_study02_access.py` (`8,300` bytes, blob
    `28ea9505ab0e4d9933452c46c556f9da25f768c5`)
- Commit `ad00cc0aac654913a3fb7a36098de4928f29a2eb`, line `99`
  - `value_sha256`:
    `b3afd64e2385e05d64a7499a4e2a286f77bc0428a4df1ab312a6bb6552c7ea5a`
  - File: `tools/study02_access.py` (`7,380` bytes, blob
    `8af2a7499d7b426460c4c4330eaa275ebca0336b`)

The inventory blobs are `b2a5af48c3fd8b9a398155c97ad50f519aa7c0da` at
`d29d15d2` (PR #173 merge on `main`) and
`76512f2cc475ebb822fac871db555d45732227cd` at `ad00cc0a` (remote branch
`feat/track25-joint-access-feasibility`, closed PR #204). None of the
four strings is a credential. Presidio reported `224` advisory findings
and zero blocking findings across `1,650` of `1,658` selected files
(`coverage_complete: false`).

A candidate review patch for `edithatogo/repository-standards` (base
`acac24ccf4dda7fe2f685db1c62d3a70dd6db92f`, local commit
`95c03b1d25405f49553afb37fdbfa05e444bc118`) appends these four entries
(`370` to `374` entries, `260,314` bytes under the unchanged `262,144`
byte limit). Local full-history verification returned exit `0` with
`44/44` reviewed and `0` blocking findings. Pushing that patch upstream
is outside this environment's repository token scope; owner reception and
consumer pin adoption remain open.

## Dependency policy failure

Job `161561282462` ran `cargo-deny 0.22.2` and reported `advisories ok`,
`bans ok`, `licenses FAILED` and `sources ok`, with six duplicate crate
warnings (`foldhash`, `getrandom`, `hashbrown`, `syn`, `windows-link`
and `windows-sys`). The five rejected crates are unchanged from the
[weekly readback](../operational-readback-20261228/README.md#rust-dependency-policy):

| Crate | Version | Declared expression |
| --- | --- | --- |
| `ar_archive_writer` | `0.5.5` | `Apache-2.0 WITH LLVM-exception` |
| `xxhash-rust` | `0.8.21` | `BSL-1.0` |
| `zstd` | `0.13.6` | `BSD-3-Clause` |
| `zstd-safe` | `7.4.2` | `BSD-3-Clause` |
| `zstd-sys` | `2.2.0+zstd.1.6.0` | `BSD-3-Clause AND BSD-2-Clause` |

No change was made to `deny.toml`. Licensing allowances remain an owner
decision.

## Preserved holds and rollback

All remaining Track 15 PR-5 operational holds stay open: ruleset
`30015852` bypass actor `15080672` reconciliation, upstream privacy
review reception and pin update, `deny.toml` licensing review, natural
Monday weekly runs and controller commissioning (`conductor/cycle.json`).
This record grants no scientific acceptance, rights approval or
publication authority.

To revert, remove this directory, remove the corresponding dated bullet
in the [Track 15 plan](../../tracks/track_15_repository_standards_20261218/plan.md)
and restore its previous SHA-256 in
`conductor/verification/maintenance-repair-20261220/track15-current-source.json`.

[run]: https://github.com/edithatogo/digitalequity/actions/runs/52244484769
