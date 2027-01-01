// SPDX-License-Identifier: Apache-2.0
#import "lib.typ": solo-document
#let packet = json("review.json")
#assert(not packet.publication_authorised and not packet.scientific_admission)
#set document(date: none)
#set page(footer: context align(
  center,
)[Internal preparation only · #counter(page).display()])
#show: solo-document.with(
  title: "Study 01: review tables",
  author: "Research preparation — authorship pending",
)
#set text(lang: "en")
#text(weight: "bold", fill: rgb("9c3b21"), packet.label)

No empirical execution, scientific admission or publication permission follows
from this document. FNQ is nested within the national frame. Fractions retain
exact precision; UNAVAILABLE is not zero and PENDING is not an observation.
The complete machine-readable tables accompany this review.

= Paired support
#figure(
  image("coverage.svg", width: 100%),
  caption: [Paired support in two separate scopes.],
)

#let coverage = packet.tables.coverage
#set text(size: 8pt)
#table(
  columns: (1fr, 2fr, 1fr, 1fr, 1fr),
  inset: 4pt,
  stroke: 0.35pt + luma(180),
  table.header([Scope], [Outcome], [Frame], [Paired], [Share]),
  ..coverage
    .slice(1)
    .map(row => (
      row.at(0),
      row.at(1).replace("_", " "),
      row.at(2),
      row.at(3),
      row.at(7),
    ))
    .flatten(),
)
#set text(size: 11pt)
The all rows count outcome–area opportunities, not people. Individual-outcome
frames count SA3s. FNQ is already included in the national frame.

= Outcome summaries
Each quantity has its own source period and units. Ratios are dimensionless.
The tables below retain one row per scope, outcome and quantity; they do not
pool people or compute a national rate. Exact five-number summaries and IQRs
are retained in contrasts.csv.

#for row in packet.tables.contrasts.slice(1) [
  #block(breakable: false)[
    #text(
      weight: "bold",
    )[#row.at(0) · #row.at(1).replace("_", " ") · #row.at(4)] \
    #text(
      size: 9pt,
    )[Period #row.at(2); measure #row.at(3).replace("_", " "); reference issue #row.at(5).] \
    #text(
      size: 9pt,
    )[Eligible #row.at(6); missing #row.at(7); median #row.at(10); Q1–Q3 #row.at(9) to #row.at(11).]
  ]
]

= Context and support diagnostics
ADII stays on its native support. A zero compatible-pair count is not a zero
association. No linked health–digital score or geographic allocation is created.

#for row in packet.tables.context.slice(1) [
  #row.at(0): IRSD below 900 share, eligible #row.at(2), missing #row.at(3),
  median #row.at(6), Q1–Q3 #row.at(5) to #row.at(7).
]
#for row in packet.tables.support.slice(1) [
  #row.at(0): native SA3s #row.at(1), provider LGAs #row.at(2), withheld #row.at(3),
  name collisions #row.at(4), compatible digital–health pairs #row.at(5).
]

= Review boundary
Count layouts require joint disclosure review of manuscript, supplements,
maps and earlier releases. The formatter cannot validate source rights,
geography, uncertainty, ethics, Indigenous governance or the input provenance.
The manuscript-source.json reference identifies the separate draft and its
repository context; its results remain pending.
