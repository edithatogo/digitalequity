# PHIDU mortality reproduction

The [qualification](qualification.json) records the exact source-bound reader,
eleven synthetic tests and independent workbook-XML comparisons. The
[method review](review.json) and [source lock](source-lock.json) are new records;
the historical PHIDU workforce and ED evidence is unchanged.

Queensland ran first: 78 native LGAs, 234 sex groups and 1,872 published measure
cells were checked. The national run then required the exact regional result
and matched its shared fields, before checking 544 native LGAs, 1,632 groups
and 13,056 cells. These counts include overlapping Queensland records in the
two source releases; they are not independent populations.

The existing fourteen-LGA FNQ selection contains 42 sex groups: 32 published
whole numbers, three unresolved fractional numbers and seven suppressed groups.
The fractions are retained without rounding. The national Sandstone suppression
block retains its blank significance marker and all six withheld numeric fields.

The final independent verifier uses Python 3.15.1 and standard-library ZIP/XML.
It imports no production modules or openpyxl, checks all metadata and scientific
claims, and binds the entire accepted output bytes. Queensland and Australia
passed 3,000 and 20,555 positive assertions, respectively. Each also passed four
semantic and five changed-byte refusal checks. Earlier Python 3.12 inspection
receipts remain external supplementary evidence.

See [execution and method limits](../../../../docs/mortality-sources.md). The
outputs reproduce one 2019–2023 observation window and published indirect
rates; no annual local observations, pooled rates or effects are generated.
Full source admission, native `dhe` qualification, scientific/community
interpretation and release remain separate requirements. Raw captures and
derived rows are outside Git.
