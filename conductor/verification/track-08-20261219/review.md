# Review Report — Track 08 operational timing

## Summary

The bounded reconciliation passed after fixes, while the original commissioning
and outage criteria remain open.

## Verification Checks

- [x] **Plan compliance** is partial. Current inventory integrity passed,
  historical coverage is incomplete, and no commissioning or control inference
  was made.
- [x] **Style compliance** passed. Acquisition remains separate, rows stay
  external and the diff contains no private source fragments or credentials.
- [x] **New tests** include 13 synthetic checks of the extraction, identities,
  dates, omissions and immutable inputs.
- [x] **Test coverage** includes direct public replay and independent parsing
  of both extracted blocks. Full scientific coverage remains unavailable.
- [x] **Test results** were 78 passed in the [focused run](execution.json). The
  core-only run agreed. An existing output was refused.

## Findings

### High — Printed marks and dates could shift while totals stayed constant

- **File**
  [tools/operating_observations.py](../../../tools/operating_observations.py#L51),
  lines 51–53, 229–231 and 282.
- **Context** Counts alone could miss reassigned row names or a valid-looking
  changed day. Both synthetic challenges failed before correction.
- **Suggestion applied** in 8900cc5. Pin the independently checked canonical
  observations before the inventory comparison. The subsequent disclosure
  review at 9667ca1 also distinguishes site count from distinct dates and keeps
  the media note out of date assignment.

```diff
  source = parse_table(read_report(root / "fnqroc.pdf"))
+ _check_observations([asdict(row) for row in source], REVIEWED_FNQ)
```

This review records implementation checks by the producing lane. Final
integration and scientific acceptance are separate.
