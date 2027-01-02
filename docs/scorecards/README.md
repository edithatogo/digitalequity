# FAIR, Sustainability & Supply-Chain Scorecards (`edithatogo/digitalequity`)

| Framework | Mode | Status / Wiring |
| --- | --- | --- |
| [fair-software/howfairis](https://github.com/fair-software/howfairis/) | Automated CI (advisory) | `.github/workflows/fair-and-scorecard-assessments.yml` (`howfairis` job, hash-pinned `0.14.2`) |
| [EVERSE-ResearchSoftware/QualityPipelines](https://github.com/EVERSE-ResearchSoftware/QualityPipelines) | Automated CI (advisory) | `.github/workflows/fair-and-scorecard-assessments.yml` (`everse-resqui` job, SHA-pinned `v0.3.0`) |
| [pangaea-data-publisher/fuji](https://github.com/pangaea-data-publisher/fuji) | Automated CI (advisory) | `.github/workflows/fair-and-scorecard-assessments.yml` (`fuji` job, digest-pinned `4.1.1`) |
| [ossf/scorecard-monitor](https://github.com/ossf/scorecard-monitor) | Automated CI (read-only) | `.github/workflows/fair-and-scorecard-assessments.yml` (`scorecard-monitor` job, SHA-pinned `v2.0.0-beta8`; complements `ossf/scorecard-action` in `standards-automation.yml`) |
| [SSI Online Sustainability Evaluation](https://www.software.ac.uk/resources/online-sustainability-evaluation) | Manual web questionnaire (no CLI/API) | Evidence mapping in [ssi-online-sustainability-evaluation.md](ssi-online-sustainability-evaluation.md) |
| [FAIRsFAIR/fair-aware](https://github.com/FAIRsFAIR/fair-aware) | Manual educational self-assessment (no CLI/API) | Evidence mapping in [fair-aware-assessment.md](fair-aware-assessment.md) |
