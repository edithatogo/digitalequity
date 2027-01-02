# FAIR-Aware Self-Assessment Record (`edithatogo/digitalequity`)

- **Framework:** [FAIRsFAIR/fair-aware](https://github.com/FAIRsFAIR/fair-aware)
  (DOI: `10.5281/zenodo.5084664` )
- **Status:** `manual_self_assessment_record` (educational self-assessment tool;
  no CLI/CI evaluation engine)
- **Last Reviewed:** 2027-01-02

- **FAIR Dimension:** Findable (F1–F4)
  - **Question Focus:** Persistent identifiers, rich metadata, registry indexing
  - **Evidence in Repository:** `CITATION.cff` , GitHub URL,
    `conductor/sources.json` , JSON Schemas
  - **Current Status:** Partial — Zenodo concept DOI pending
- **FAIR Dimension:** Accessible (A1–A2)
  - **Question Focus:** Open protocol access & metadata persistence
  - **Evidence in Repository:** Public HTTPS GitHub repo, public source-only
    manifests (no raw private data in git)
  - **Current Status:** Complete for code/metadata
- **FAIR Dimension:** Interoperable (I1–I3)
  - **Question Focus:** Standard vocabularies, schemas, open formats
  - **Evidence in Repository:** JSON Schema Draft 2020-12
    (`frontier/*.schema.json`, `tests/interop/*.schema.json` ), PyArrow IPC,
    Rust/Python interop
  - **Current Status:** Complete
- **FAIR Dimension:** Reusable (R1–R1.3)
  - **Question Focus:** Clear licence, provenance, community standards
  - **Evidence in Repository:** Apache-2.0 `LICENSE` , `CITATION.cff` , SHA-256
    verification receipts (`conductor/verification/`), `howfairis` + `F-UJI` +
    `resqui` CI
  - **Current Status:** Complete for provenance; formal dataset release pending
