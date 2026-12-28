# Reading the synthetic household cascade

This is an offline accounting example for the [household fit](household-fitting.md).
The version `0.2.0-draft` outputs change the scenario, units, counts and replay.
Discard earlier quantity and price comparisons. The earlier implementation
emitted events on empty cells, counted cells in some stage totals, reused
the occurrence draw for power duration, priced units without a tariff and
repeated subgroup populations across alternatives.

## Population and timing

One row represents a fitted cell. Its whole nonnegative integer household
count shares one draw per trigger. This induces perfect dependence within
a cell. Splitting a cell or changing its identifier can change the result.
Validate the complete frame, including synthetic status, declared total,
unique row identifiers, positive support per area and geography labels.
Retain empty cells for governance checks and skip them for all events.
Snapshot inputs at ingestion. Reject extra metadata, conflicting source
pins, reserved governance dimensions and duplicated geography labels
that disagree with or lack a matching row label. A minimal fitted frame
declares its areas, rows, total, synthetic status and evidence class.

For a string key, read the first four bytes of SHA-256 of its UTF-8 text
as an unsigned big-endian integer and divide by 2³². Prefix each suffix
below with `<seed>:<household_id>:`. A trigger passes strictly below its
threshold. These illustrative choices have no calibration to cyclone,
outage, transport or clinical records. The reported order of stages does
not establish a time sequence. The [scheduler](kairos-schedules.md) has
zero dispatches here.

- **Wind impact**
  - **Rule** — `wind` below 0.18
  - **Quantity per household reaching the stage** — No ledger entry
- **Flood inundation**
  - **Rule** — `flood` below 0.12
  - **Quantity per household reaching the stage** — No ledger entry
- **Power loss**
  - **Rule** — `power` below 0.30
  - **Quantity per household reaching the stage** — 1 + floor(72 × draw for
    `power:duration`) ticks
- **Battery depletion**
  - **Rule** — Power loss and `battery` below 0.55
  - **Quantity per household reaching the stage** — Half the power ticks rounded
    down, at least one tick
- **Tower backhaul loss**
  - **Rule** — `tower` below 0.40
  - **Quantity per household reaching the stage** — No ledger entry
- **Road severance**
  - **Rule** — `road` below 0.25
  - **Quantity per household reaching the stage** — No ledger entry
- **Retrieval delay**
  - **Rule** — Road severance or power loss, counted once
  - **Quantity per household reaching the stage** — 1 + floor(48 × draw for
    `retrieval`) ticks
- **Emergency department surge**
  - **Rule** — Retrieval delay and `ed` below 0.20
  - **Quantity per household reaching the stage** — One illustrative
    presentation

Multiply each quantity by the cell count. A household-tick has no assigned
clock duration or financial value. Counts can overlap across stages. The
number of ledger entries is neither a household total nor a rate.

## Staging and release limits

The usage ledger has no quotes. The strategy draft has one subgroup per
area and one score per area and lever. Scores are arbitrary deterministic
draws. The field `affected_households` identifies the full scenario
population of each area for each alternative. It does not count event
incidence. The strategy export excludes household records and keeps
separate copies of its subgroup lists. There is no priced time horizon,
baseline health, net benefit or policy ranking.
The provider revisions identify intended integrations only.

The run identifier binds the scenario seed, schema and population. The
replay digest covers the bundle, including holds, except for the digest
field itself. Before staging, rebuild the scenario from its population and
seed and compare the outputs. This checks consistency, not authenticity.
Both exports accept only synthetic SA3 examples. An ILOC or IARE cell
blocks either export, even if empty or accompanied by a receipt. Receipt
shape is informational in the absence of protected strata. Analytical
admission, public release and valuation remain separate decisions.

## Reproduction

Run the two offline commands in [household fitting](household-fitting.md#independent-checks).
At seed 20231213 the five example areas contain 2,500 synthetic households
in 235 active cells. In the order listed above, stage totals are 444, 159, 783,
531, 890, 568, 1,246 and 317. There are 258 usage entries and 25 strategy
rows. The replay SHA-256 is
`eb49e0952cbb417b7cb73d283dabf4f5557f8e41bdc9cde29a09ce8cddeaecbf`.

If a check fails, hold both exports. Restore an earlier draft only to
reproduce historical behaviour. Keep the old resource and price outputs
excluded from interpretation.
