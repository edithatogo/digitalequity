# FAIR-Aware Self-Assessment Record (`edithatogo/digitalequity`)

- **Framework:** [FAIRsFAIR/fair-aware](https://github.com/FAIRsFAIR/fair-aware) (DOI: `10.5281/zenodo.5084664`)
- **Status:** `manual_self_assessment_record` (educational self-assessment tool; no CLI/CI evaluation engine)
- **Last Reviewed:** 2027-01-02

| FAIR Dimension | Question Focus | Evidence in Repository | Current Status |
| --- | --- | --- | --- |
| Findable (F1–F4) | Persistent identifiers, rich metadata, registry indexing | `CITATION.cff`, GitHub URL, `conductor/sources.json`, JSON Schemas | Partial — Zenodo concept DOI pending |
| Accessible (A1–A2) | Open protocol access & metadata persistence | Public HTTPS GitHub repo, public source-only manifests (no raw private data in git) | Complete for code/metadata |
| Interoperable (I1–I3) | Standard vocabularies, schemas, open formats | JSON Schema Draft 2020-12 (`frontier/*.schema.json`, `tests/interop/*.schema.json`), PyArrow IPC, Rust/Python interop | Complete |
| Reusable (R1–R1.3) | Clear licence, provenance, community standards | Apache-2.0 `LICENSE`, `CITATION.cff`, SHA-256 verification receipts (`conductor/verification/`), `howfairis` + `F-UJI` + `resqui` CI | Complete for provenance; formal dataset release pending |
