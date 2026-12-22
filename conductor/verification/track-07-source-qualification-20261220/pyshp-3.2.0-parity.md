# ASGS 2021 reader upgrade parity

Local-only Linux x86-64 comparison on 21 December 2026 (UTC), based on
PR #94 at `58e18b2584cb7611a537295426ca685c92b935e1` and receiving baseline
`dc94e83063357bbd16312ee5d22104d269c1c416`. CPython 3.15.1,
openpyxl 3.1.5 and et-xmlfile 2.0.0 were unchanged. The reader was
compared at exactly pyshp 2.3.1 and 3.2.0.

The four analytical inputs matched the sizes and digests in the
[historical national receipt](../continuation-20261218/sources/track07-geography-national.json).
Both versions yielded equal source-record counts (368,286 Mesh Blocks,
368,285 workbook rows after parsing, 61,845 SA1s and 2,473 SA2s), 25,418,422
people nationally, and 285,701 in the fixed six-area FNQ baseline. All
four output files matched those in the historical receipt byte for byte:

- **Output:** meshblock_native_crosswalk_2021.csv
  - **SHA-256:**
    `6015074a8046966527df5b585c002054fc38754fc7898e14a02cca81c8f14053`
- **Output:** sa3_meshblock_population_2021.csv
  - **SHA-256:**
    `ccdd7978011702a56e98a8ce17cd2caff2760c1c9471cf8d25e166a1a3ade7f5`
- **Output:** special_purpose_population_2021.csv
  - **SHA-256:**
    `24ac76251a582a7ab50616ad6dc610d2c736595283777cec5f780d8ebe1a9233`
- **Output:** summary.json
  - **SHA-256:**
    `69df3e18559cb765fb7683be0b4bed3e97d2fa2cc33ffb626c094df595371cb9`

This is analytical reader parity, not a new source admission or a completed
end-to-end replay with a newly fetched rights snapshot. The live ABS terms
HTML had SHA-256
`9a3c6e8ac0b64a23c05102a719df3eeb3341b9906a46d9a317d6553d81e28ea9`;
it did not match the admitted snapshot
`4171bcfa2233ea557d43b207a4cf43a6a09cf1e7f71b059e74ebbcfd59b68f2c`.
The existing terms check, historical receipt and rights boundary remain
unchanged. The differing snapshot is not admitted by this change.
