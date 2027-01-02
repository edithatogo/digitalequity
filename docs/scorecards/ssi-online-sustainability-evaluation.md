# SSI Online Sustainability Evaluation — Evidence Mapping (`edithatogo/digitalequity`)

- **Framework:**
  [Institute for Research Software (formerly SSI) Online Sustainability Evaluation](https://www.software.ac.uk/resources/online-sustainability-evaluation)
- **Status:** `manual_portal_submission_pending` (web-only questionnaire; no
  CLI, API, or GitHub Action exists)
- **Last Reviewed:** 2027-01-02

- **Evaluation Area:** Licensing & Open Source
  - **Repository Evidence:** `LICENSE` (Apache-2.0), `CITATION.cff`
  - **Gap / Action:** Complete
- **Evaluation Area:** Documentation & Onboarding
  - **Repository Evidence:** `README.md` , `docs/` , `conductor/`
  - **Gap / Action:** Keep onboarding concise
- **Evaluation Area:** Testing & CI Automation
  - **Repository Evidence:** `tools/verify.py` ,
    `.github/workflows/contracts.yml` , `outcomes-estimator.yml` ,
    `standards-automation.yml`
  - **Gap / Action:** Complete
- **Evaluation Area:** Supply-Chain & Security
  - **Repository Evidence:** `ossf/scorecard-action` + `ossf/scorecard-monitor`
    , `renovate.json` , `privacy-secrets` , `opengrep`
  - **Gap / Action:** Single-maintainer review bottleneck
- **Evaluation Area:** Citation & Preservation
  - **Repository Evidence:** `CITATION.cff` , `packages/epistemic-publication/`
  - **Gap / Action:** Zenodo archival DOI pending release readiness
- **Evaluation Area:** Community & Governance
  - **Repository Evidence:** `.github/ISSUE_TEMPLATE/` ,
    `.github/pull_request_template.md`
  - **Gap / Action:** External reviewer/contributor participation pending
