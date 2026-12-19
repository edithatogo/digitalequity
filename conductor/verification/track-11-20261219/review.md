# Review Report — Track 11 historical and economic screens

## Summary

The separate calendar, comparability and spending checks passed after fixes,
while identification and incremental cost-effectiveness remain unestablished.

## Verification Checks

- [x] **Plan compliance** is partial. Historical evidence and hospital spending
  were verified, and the original study gates remain active.
- [x] **Style compliance** passed. The command is offline, source editions are
  pinned and the diff contains no private source rows or credentials.
- [x] **New tests** include 12 synthetic checks of quantities, rounding,
  suppression, vintages, service dates and period support.
- [x] **Test coverage** includes negative cases and separate XML and CSV checks
  of real files. No causal or economic fit was attempted.
- [x] **Test results** were 59 passed in the [focused run](execution.json). A
  substituted source was refused with empty stdout.

## Findings

### Medium — Currency display exposed sub-cent parser differences

- **File** [tools/pph_costs.py](../../../tools/pph_costs.py#L60), lines 60–66.
- **Context** Independent XML extraction found 355 of 480 workbook expenditure
  values differed from floating-point conversions beyond cents. All 480 totals
  and 920 calculated averages agreed to cents. Reporting extra digits obscured
  this distinction.
- **Suggestion applied** in 91c9cae. Round each displayed amount independently.
  The synthetic rounding test distinguishes dividing the original from dividing
  the rounded total.

```diff
+ display = "np" if spending == "np" else _average(spending, 1)
- "expenditure_aud": spending,
+ "expenditure_aud": display,
```

### Medium — Dropping a very small correspondence could go undetected

- **File** [tools/pph_history.py](../../../tools/pph_history.py#L160), lines 160–184.
- **Context** Same-code presence alone missed a missing tiny outbound link in a
  synthetic failure. All six selected source weights close exactly in the
  reviewed ABS file.
- **Suggestion applied** in 91c9cae. Check exact decimal totals by selected
  origin and reject malformed weights. No tolerance or renormalisation was
  introduced.

```diff
+ if any(sum(w for (src, _), (w, _) in links.items() if src == c) != 1
+        for c in FNQ):
+     raise ValueError("incomplete FNQ correspondence weights")
```

The subsequent service-date review at cace2a6 checked absent, repeated and
unzoned publication metadata. Both service exposures remain unassigned. These
are producing-lane verification records. They do not represent scientific
sign-off.
