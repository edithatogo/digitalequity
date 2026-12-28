# ADII dashboard reference edition, 26 December 2026 UTC

The [first check](https://github.com/edithatogo/digitalequity/actions/runs/52006240328/job/160797777884)
and [repeat](https://github.com/edithatogo/digitalequity/actions/runs/52006356581/job/160798146685)
on the received [#202](https://github.com/edithatogo/digitalequity/pull/202)
revision agree on every field apart from run ID. Both reproduced all four
direct responses from the [two earlier failed chart preflights](../track22-source-rechecks-20261226/README.md).
**Neither check sent a chart request.** Three HTML pages still differ from
the [original edition](../../protocols/track07-adii-2024-lock.json). Only
the script matches that edition. A changed file can have the same length.

- **Terms**
  - **Original bytes** — 54,680
  - **Later bytes** — 54,680
  - **Literal indicators found** — text, data, logo, 2024, sample size, export,
    licence link
- **Methods**
  - **Original bytes** — 134,663
  - **Later bytes** — 134,708
  - **Literal indicators found** — data, 2024, survey, small area, sample size
- **Help**
  - **Original bytes** — 141,078
  - **Later bytes** — 141,204
  - **Literal indicators found** — data, sample size, export
- **Warning script**
  - **Original bytes** — 48,053
  - **Later bytes** — 48,053
  - **Literal indicators found** — Checked as bytes only

The [screen](../../../docs/adii-regional-replay.md#reference-edition) found a
CC BY-NC-SA 4.0 link on the terms page. The indicators can occur in
different parts of a page or in a negative statement. They cannot
establish the scope of the grant, whether the sample warnings still
mean the same thing, or how the survey supports an estimate.
Keep the previous evidence, including the terms and logo exclusion for
the original edition, unchanged. Retain the hold on a new regional
comparison pending review of all three changed pages. No new data use,
governance, redistribution or publication decision follows.

## Verification

The [decision](./decision.json) records the tested source, the redirect
correction, three independent software reviews, 11 required check IDs,
both archive and receipt digests and all literal outcomes. Both source
jobs ran after the merge. The first job finished before the second
workflow was created. No page bytes or page text are retained here.
Verify the two aggregate receipts with Python 3.15.1 from the repository
root. Preserve the stored JSON order.

```python
from pathlib import Path
from hashlib import sha256
import json

folder = Path("conductor/verification/track22-adii-references-20261226")
d = json.loads((folder / "decision.json").read_bytes())
for check in d["attempts"]:
    identity = dict(schema_version=d["schema_version"], git_revision=check["main_commit"],
                    run_id=str(check["run"]), run_attempt=str(check["attempt"]),
                    event=check["trigger"])
    payload = {**identity, **d["common_result"]}
    raw = (json.dumps(payload, indent=2, ensure_ascii=False,
        allow_nan=False) + "\n").encode()
    assert sha256(raw).hexdigest() == check["receipt_sha256"]
```

If the editions diverge, retain this record and start a separate
review. To withdraw this readback, revert its plan reference and this
decision together. Preserve all earlier outcomes.
