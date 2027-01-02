# Epistemic publication 0.1.0

This independently versioned, dependency-free Python package provides four
reusable structural capabilities: bivariate uncertainty classification and cell
painting, complementary-suppression screening, bounded PMTiles v3 header
inspection, and a four-gate publication screen. Digital Equity is its current
canonical repository owner. The package imports no Digital Equity modules and
contains no Australian geography codes, source acquisitions or research results.

`structural_pass` describes a software check. Every result carries
`publication_authorised: false`. A passing screen never supplies source rights,
scientific identification, authenticated governance approval or permission to
publish research. The application retains those decisions and its geographic
validation, captions, attribution, provenance and layout.

## Python interface

```python
from epistemic_publication import classify_vsup_cell, screen_complementary_suppression

style = classify_vsup_cell(x=0.6, y=0.2, uncertainty=0.4, status="modelled_scenario")
assert style["bin_id"] == "mid_lower"  # mean of the two scores is below 0.5
assert style["publication_authorised"] is False

screen = screen_complementary_suppression(
    [{"id": "cell-1", "stratum": ["region", "small_area"], "value_status": "suppressed"}],
    [["region", "small_area"]],
)
assert not screen["structural_pass"]
```

`classify_vsup_cell` takes dimensionless binary64 scores in `[0, 1]`.
Suppressed and unknown scores must be null; observed zero remains numeric.
Missing uncertainty on a numeric cell retains the historical display default
`0.15` . That default is a display policy, not measured uncertainty. The
thresholds
are `0.35` and `0.65` ; high-certainty axis thresholds are `0.5` . Generic bin
names
`high_x`, `high_y` and `high_both` leave domain labels to the caller.

`paint_vsup_cell` applies the same palette, hatching and label contrast to an
existing canvas exposing `rect`, `hatched_rect` and `text`. It preserves the
historical rendering operations without adding a renderer framework. Geographic
layout, canvas implementation, SVG/PDF provenance and legends stay with the
application. Cell-level painting does not authorize release of the figure.

`screen_complementary_suppression` requires unique cell identities and keeps
each
ordered stratum tuple separate.
One suppressed cell and a published total in the same stratum fail its screen.
Two suppressed cells at different geographic scales cannot protect each other.
Passing this necessary singleton check does not prove protection against all
overlapping tables or other linear constraints.

`inspect_pmtiles_header` inspects only the 127-byte header. The named
`pmtiles-v3-publication-bounds-v1` profile requires the entire root directory in
the first 16 KiB, nonempty metadata and tiles, nonoverlapping bounded sections,
valid geographic/center/zoom bounds and, when supplied, sufficient archive size.
The caller supplies an optional spatial envelope. Raw signed E7 coordinates
govern the bounds; six-decimal display coordinates preserve the old display
convention. Unsigned 64-bit counts/offsets use decimal strings in results, so an
Arrow int64 boundary cannot lose their precision. Unknown counts remain `"0"`
as PMTiles specifies. Directory contents, tiles, geometry and disclosure inside
tiles are not decoded or certified.

`screen_publication` accepts the normalized record and bundle fields specified
in `request.schema.json`. It checks exact source-licence separation, singleton
suppression, consistent epistemic/synthetic labels, and the structural presence
of a governance receipt for protected records. A nonempty receipt identifier and
signer are not authenticated signatures: `governance_approval` remains false.
An inherited promotion hold is never cleared. Scientific limitations, nulls,
protected status, units and precision remain explicit. `causal_estimate` is
refused in this bounded version. Licence partition names are caller-admitted
metadata, not a legal assessment by this package.

## Versioned exchange and qualification

The package version is `0.1.0` , algorithm contract is
`epistemic.publication.v1` ,
and separate request, response and exchange schemas end in `.v1`. The repository
qualification driver uses its existing `frontier/provider_ipc.py` transport;
the package itself has no transport dependency. It records the exact provider
revision/tree/source inventory, method, units, precision, protected status,
holds, input/stream/output hashes and a separately decoded Arrow round trip.

The CPython 3.15.1 driver is `../../tests/verify_epistemic_publication.py`.
`tests/frozen-controls.json` records the exact original Git revision, whole-file
hashes and verbatim source elements retained as independent historical controls.
Those controls are included in a source distribution for reproducibility but
excluded from the wheel. They are never production imports. Qualification is
synthetic software evidence only.

Build offline with the pinned, bundled uv 0.13.15 backend:

```sh
uv build --offline --no-python-downloads --wheel \
  --out-dir /tmp/epistemic-wheel .
```

The current additive extraction changes no production consumer. Stage A still
requires independent review and protected receiving of the exact qualified
revision. Production redirection and retirement belong to a later received
change. The historical unpublished Rust kit is not this package and has not
been reopened or requalified by these Python results.
