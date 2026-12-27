# Comparing the regional digital inclusion dashboard

Select `adii-fnq` on the existing read-only source preflight in Actions.
This is a separate check from the [2025 report](adii-report-replay.md).
The [2024 selection](../conductor/protocols/track07-adii-2024-lock.json)
fixes the assessment before retrieval. The [prior regional decision](../conductor/verification/continuation-20261218/sources/track07-adii-fnq.json)
fixes both expected output hashes. The [dashboard reader](../tools/adii_lga.py)
must match the original reader. The new [preflight](../tools/verify_adii_dashboard.py)
records the current helper digests separately.

## Acquisition

Only a manual run on the main branch of the registered repository
can request the public selections. First check the four existing references
for terms, methods, help and display warnings. A reference can take at most
one HTTPS redirect. Require a successful HTTP 200 response with the
registered size and SHA-256. A mismatch stops the run before any chart
requests.

Next request the four registered public charts in Queensland for the
2024 wave. These forms select the index, access, affordability and digital
ability using the national comparison. They submit only the fixed public
menu values. The forms permit no redirects. No account information,
survey records, user files, or research results are sent. No national
expansion is selected here. Any changed response blocks the comparison.

## Offline comparison

In a temporary directory, compare the chart and export literals using
the existing Track 07 reader. Never run the source script. Require the
registered 78 Queensland labels across the four charts, then restrict to
the same 14 provider labels in Far North Queensland. Check the status,
input identities, selection, and bytes of the 56-cell CSV and its summary.
Repeat in a fresh directory and compare the replay receipts.
Require separate, single-link regular files for every input and
each readback. After the second pass, check that the first output
set and all eight source files still match their hashes. Only the
aggregate decision, counts, status and checksums can be retained. This
is a within-job replay. A separate acquisition is required for an
independent repeat.

Treat the published values as modelled small-area estimates. The
provider supplies no geography vintage or uncertainty intervals here.
A provider label cannot establish an ABS code, SA3 allocation, health
service catchment or population denominator. Keep every low-sample
warning, unavailable score and export conflict withheld under the
registered rules. Passing this regional comparison cannot qualify GSS,
a national panel, empirical identification, individual communities, a
CARE exception or a publication.

Preserve the Australian Digital Inclusion Index attribution in the
registered source entries and CC BY-NC-SA 4.0 for the specified text
and data. Exclude logos. The website script is inspected only for the
meaning of the warnings. No redistribution permission for the script
or original responses is assumed. Do not retain the temporary tables
or publish the scores.

## Software and rollback

Check `.venv/bin/python --version` for 3.15.1. Then run `make verify`
from the repository root. The standard profiles cover
the invented charts, disagreement, failed transport, readback, and prior
receipt checks. A software pass grants no source admission.
To withdraw this option, revert the workflow selection, preflight, tests
and live Track 15 bindings. Keep the Track 07 parser and receipts intact.

## Reference edition

The [two 26 December failures](../conductor/verification/track22-source-rechecks-20261226/README.md)
had the same three new page hashes. Only the warning script matched
its original hash. To test whether those four observations recur, choose
`adii-references` on the existing manual main workflow. This selection
does not enable the earlier `adii-fnq` comparison.

The [reference checker](../tools/verify_adii_references.py) reads the
original protocol and the pinned [paired outcomes](../conductor/verification/track22-source-rechecks-20261226/preflights.json).
Request only the four fixed references. Disable redirects for these
requests before checking the responses. Accept only the identical direct
HTTP results, lengths and digests observed in both attempts. The `exact`
field on each observation still compares with the original protocol.
An exact repeat of the later edition therefore has three false fields
and one true field.

Read each reference twice from its own temporary file. For the three
HTML pages, case-fold the UTF-8 text fragments and join them with single
spaces for a separate SHA-256. Skip scripts, style, template and noscript
content. Record simple word and phrase indicators and the presence of an
anchor to the exact HTTPS CC BY-NC-SA 4.0 licence path. No anchor is
followed. The script is checked as bytes only.

A screen can succeed with missing words. The indicators record literal
matches anywhere in the parsed text, including navigation, hidden text or
a negated statement. They do not establish the scope of the licence, the
survey design, the meaning of a warning or equivalence with earlier pages.
The summary retains no page text. It never authorises a form submission,
reuse, attribution change or redistribution. A source review must resolve
the differences before registering another dashboard comparison.
To withdraw this check, revert its driver, selection, tests and new live
bindings. Preserve both earlier attempts and the original lock.
