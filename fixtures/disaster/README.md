# Independent disaster-continuity reference

`minimal.json` is project-authored synthetic input/output evidence with 12
tables and 40 rows. `source.txt` is its immutable source/terms receipt;
`expectations.json` records independent numerical answers. No native geometry
or graph computation is claimed here.

Origins X, Y and Z represent 40, 35 and 25 people in one native MB support.
Their baseline route times are 20, 40 and 15 minutes, all below the declared
60-minute threshold. Two declared host services serving X/Y share a synthetic
RAN; Z has a separate source. A stipulated shared-RAN failure and closure of
Y's bridge yield new mobile loss 75, new ground-access loss 35 and joint new
loss 35. The joint count is not 110.

An unknown serving relation for Y leaves new mobile loss 40–75, ground loss 35,
joint loss 0–35 and unknown outcome population 35. Exposure-only retains
exposure context for 75 people but no numeric service-loss claim. Provider
reports retain two report identities and one explicitly stipulated common-event
identity. The reversed-time hazard row preserves its native timestamps with
unknown canonical times; the first real importer conservatively excludes such
rows instead.

Independent duration examples convert 10 hours to 36,000 seconds and 4 hours to
14,400 seconds before subtraction. Eight grid hours with 12 hours of backup
yield zero stipulated outage; 16 grid hours with 12 backup hours yield four
hours, or 300 conditional person-hours for 75 people. These assumptions do not
establish an asset's observed backup capacity.

Overlapping vulnerability marginals of 20 and 30 among 40 people give a 30–40
union. A four-cell wet/dry/cloud/no-data reference has 25% wet, 25% dry and 50%
unknown total support, with 50% wet among valid observations. This is a raster
quality-mask contract example; no raster importer is implemented or qualified
by it.

The three representative points reuse authored geometry bytes. Native spatial
tests must use separately constructed locations and independently verified
overlap answers. These rows cannot be used as evidence that the stated 75
people actually intersect a real hazard polygon.

Run the structural and independent arithmetic oracle with:

```sh
.venv/bin/python tests/test_disaster_contracts.py
```

Production schema composition, native GeoParquet validation and the Rust
semantic guard require their own CLI qualification after integration. The
recorded staged red/green evidence is external to this fixture, so it cannot be
confused with a completed real-data analysis.
