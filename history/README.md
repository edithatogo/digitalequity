# Original local foundation history

The initial project was developed locally before the user supplied the GitHub
repository. This Git bundle preserves its original commits through
`ccafe0dd3faa499bd7a50b83b92b0cf779889c8b`, including the architecture,
accepted nine-slice foundation and reviewed fixes. The GitHub connector imports
the verified tree under a new receiving commit; it does not rewrite these
original objects.

- Bundle: `track00-local-history.bundle`
- SHA-256: `198b4c5031e10dfaaf90a50aa1ad6c63694bf2066e0807dd65c9ce4a3ffad3eb`
- Original branch: `complete/track-00`

To inspect or restore the original history from a cloned repository:

```sh
git bundle verify history/track00-local-history.bundle
git clone --branch complete/track-00 history/track00-local-history.bundle /absolute/new/history-checkout
```

The Conductor submodule remains the public upstream gitlink, separately pinned
in the parent tree. Real source datasets and native binaries are not in this
history bundle.

## Original Track 01 history

The incremental `track01-local-history.bundle` preserves the original four
phase commits, frozen analysis protocol and XML correction through
`f49131781c4edca6399a28d5e89975c802338d88`. SHA-256:
`fb6228c8e235fdb0f200c8267431e6e2efd2e9c0d32ccabd7ac594163b7bcaa3`. It depends
on the foundation objects in the Track 00 bundle. Restore the foundation first,
then:

```sh
git -C /absolute/new/history-checkout fetch \
  /absolute/repository/history/track01-local-history.bundle \
  refs/heads/implement/track-01-coverage-discrepancy:refs/heads/restored-track01
git -C /absolute/new/history-checkout checkout restored-track01
git -C /absolute/new/history-checkout rev-parse HEAD
```

A fresh restore reproduced commit `f49131781c4edca6399a28d5e89975c802338d88`
and tree `b2b8064d7492153b5d443b39c78f7b3efb6479dd`. See
[restore receipt](../conductor/verification/track-01/history-restore.json).
Final completion-document commits live in the receiving Git history; this
bundle freezes the qualified production source. Real datasets and native
binaries are excluded.
