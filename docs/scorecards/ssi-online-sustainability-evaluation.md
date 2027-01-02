# SSI Online Sustainability Evaluation — Evidence Mapping (`edithatogo/digitalequity`)

- **Framework:** [Institute for Research Software (formerly SSI) Online Sustainability Evaluation](https://www.software.ac.uk/resources/online-sustainability-evaluation)
- **Status:** `manual_portal_submission_pending` (web-only questionnaire; no CLI, API, or GitHub Action exists)
- **Last Reviewed:** 2027-01-02

| Evaluation Area | Repository Evidence | Gap / Action |
| --- | --- | --- |
| Licensing & Open Source | `LICENSE` (Apache-2.0), `CITATION.cff` | Complete |
| Documentation & Onboarding | `README.md`, `docs/`, `conductor/` | Keep onboarding concise |
| Testing & CI Automation | `tools/verify.py`, `.github/workflows/contracts.yml`, `outcomes-estimator.yml`, `standards-automation.yml` | Complete |
| Supply-Chain & Security | `ossf/scorecard-action` + `ossf/scorecard-monitor`, `renovate.json`, `privacy-secrets`, `opengrep` | Single-maintainer review bottleneck |
| Citation & Preservation | `CITATION.cff`, `packages/epistemic-publication/` | Zenodo archival DOI pending release readiness |
| Community & Governance | `.github/ISSUE_TEMPLATE/`, `.github/pull_request_template.md` | External reviewer/contributor participation pending |
