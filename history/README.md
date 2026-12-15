# Original local foundation history

The initial project was developed locally before the user supplied the GitHub repository. This Git bundle preserves its original commits through `ccafe0dd3faa499bd7a50b83b92b0cf779889c8b`, including the architecture, accepted nine-slice foundation and reviewed fixes. The GitHub connector imports the verified tree under a new receiving commit; it does not rewrite these original objects.

- Bundle: `track00-local-history.bundle`
- SHA-256: `198b4c5031e10dfaaf90a50aa1ad6c63694bf2066e0807dd65c9ce4a3ffad3eb`
- Original branch: `complete/track-00`

To inspect or restore the original history from a cloned repository:

```sh
git bundle verify history/track00-local-history.bundle
git clone --branch complete/track-00 history/track00-local-history.bundle /absolute/new/history-checkout
```

The Conductor submodule remains the public upstream gitlink, separately pinned in the parent tree. Real source datasets and native binaries are not in this history bundle.
