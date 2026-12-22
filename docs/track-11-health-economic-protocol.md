# Track 11 conditional health economic protocol

Status: **preparation reviewed; empirical evaluation on scientific hold**.
Version: `track11-conditional-economics-20261220-v1`. Evidence baseline:
`221369dba5d91396bc1950e50d7378754b9dec5f`.

This document fixes the preparation, source-selection and refusal rules for
TRACK-11-PR-3. It is not a scientifically accepted economic model. Independent
preparation review passed; scientific protocol acceptance remains pending. It
supplies no effects, probabilities, costs, utilities or
willingness-to-pay threshold. The
[machine-readable companion](../conductor/protocols/track-11-conditional-economics-20261220.json)
retains all eight economic gates and null numerical outputs. An amendment
record and independent review are required before activating an empirical
analysis.

## Decision and scope

The contemplated decision is whether a defined MBSP mobile-availability build
or upgrade should be implemented for an eligible FNQ service area, compared
with the contemporaneous service trajectory without that specific project.
The comparator includes other networks, maintenance and secular changes that
would have occurred. It does not mean no mobile service, zero expenditure or
an area absent from the funded register. A retrospective effect of earlier
rollout is not automatically the effect of a future investment.

MNHP backup-power hardening is a different intervention. Its battery labels
cannot define MBSP treatment or be pooled into the MBSP economic effect.
A hardening analysis requires its own exposure, outage, comparator and
resource records before adopting this protocol.

The independent causal protocol must first fix the intervention version,
technology, service geography, timing, assignment unit, health-outcome support
and estimand. Economic analysis inherits that exact population and
counterfactual. It must not broaden a source-LGA selection into an exposed
population or reinterpret an availability effect as an effect of individual
telehealth use.

### Conceptual decision tree

The circles below denote unresolved joint trajectories. They do not assert
clinical states or assign probabilities. The diagram defines the decision
boundary; it is not an executable stochastic model.

```mermaid
flowchart TD
    D{"MBSP build or upgrade decision"} --> I["Defined availability project"]
    D --> C["Contemporaneous status quo"]
    I --> JI(("Joint service and health trajectory"))
    C --> JC(("Joint service and health trajectory"))
    JI --> OI["Intervention resources and health outcomes"]
    JC --> OC["Comparator resources and health outcomes"]
    JI -. "Missing or incompatible evidence" .-> H["Hold the corresponding estimate"]
    JC -. "Missing or incompatible evidence" .-> H
```

No Markov states, transition probabilities, survival extrapolation, disease
mix or cycle correction are selected. Add a state-transition diagram only if
admitted longitudinal evidence and the decision horizon require such a model.

## Decision-maker, perspective, horizon and price basis

The proposed primary analysis is a health-focused evaluation of the complete
incremental project resource cost and its health-related consequences.
Telecommunications capital, installation, maintenance and replacement costs
must remain visible alongside health-service costs, regardless of which payer
incurs them. This is a restricted perspective, not a claim to a complete
societal cost-benefit analysis. Unmeasured education, employment, safety and
other non-health benefits remain explicitly outside the quantified result.

Report a separate healthcare-system component and a separate public-sector
budget analysis when their inputs are available. The healthcare component
alone cannot establish the cost-effectiveness of the whole infrastructure
investment. For a resource-cost analysis, count each resource once; a grant
and the expenditure it finances are not two resources. In the payer budget
analysis, show the actual payments and recipients separately.

The primary horizon is confined to the common, admissible follow-up window
fixed by the causal design before inspecting effects. Its start, end and
length remain unselected until operational timing and compatible outcomes
are admitted. Do not select a lifetime horizon from an assumed persistent
benefit. A longer project-life analysis needs evidenced asset lives, ongoing
service and health effects, replacements and residual value. Until then a
truncated health analysis must explicitly state that it cannot settle the
whole-life investment decision.

Use a single declared AUD price year, distinct from observation year and
publication year. Keep capital and recurrent resource quantities separate
from prices. Preserve the original price and inflation series and justify
the applicable index. Neither a funding announcement nor a programme-wide
grant divided by funded sites is a local marginal resource price.

### Discount options and their authority

The PBAC September 2016 methods provide a possible health-reference option:
5% annually for both costs and health outcomes extending beyond one year,
with 3.5% and 0% sensitivity cases. Its preferred perspective concerns the
healthcare system, and its remit is medicine reimbursement. Adopting this
option for telecom research would be an explicit research choice, not a
Queensland telecom investment requirement.
[PBAC 3A.1, sections 3A.1.4–5](https://pbac.pbs.gov.au/section-3a/3a-1-overview-and-rationale-of-economic-evaluation.html)

Queensland Treasury's August 2024 PAF guidance requires a project-justified
discount rate and consistency between real or nominal values and rates.
It also describes a business-as-usual comparator that can incur costs.
The programme investment rate therefore remains unselected pending the
decision problem and scientific review.
[PAF, section 2.2.1 and Appendix B, section 3](https://www.treasury.qld.gov.au/files/paf-cost-benefit-analysis.pdf)

A future executable protocol must specify the valuation date, within-period
timing and treatment of costs incurred before activation. Do not combine
nominal future cash flows with a real discount rate or discount a value twice.

## Eight requirements and their current disposition

- **Requirement:** Identified effects
  - **Current status:** Missing
  - **Evidence needed to release the hold:** Reviewed causal design and
    independently checked effects on this population, time support and outcome
    scale.
- **Requirement:** Resource quantities
  - **Current status:** Insufficient
  - **Evidence needed to release the hold:** Matched incremental equipment,
    installation, operating and healthcare resource use for both strategies;
    units, periods, missingness and source identities.
- **Requirement:** Unit costs and price year
  - **Current status:** Insufficient
  - **Evidence needed to release the hold:** Compatible local opportunity or
    marginal resource prices, a declared AUD year and justified conversion.
    Separate reimbursement and budget values.
- **Requirement:** Perspective and horizon
  - **Current status:** Missing
  - **Evidence needed to release the hold:** Reviewed decision-maker, included
    resources and populations, exact common follow-up and treatment of capital
    beyond that window. This document contains a proposal only.
- **Requirement:** Discounting
  - **Current status:** Missing
  - **Evidence needed to release the hold:** Reviewed rate, rationale, base
    date, real/nominal basis and timing conventions. Published reference options
    alone do not pass the gate.
- **Requirement:** Outcome–utility mapping
  - **Current status:** Missing
  - **Evidence needed to release the hold:** Compatible health-state or
    preference-based observations and duration, or an externally validated
    mapping with transportability evidence.
- **Requirement:** Joint uncertainty
  - **Current status:** Missing
  - **Evidence needed to release the hold:** A defensible joint distribution or
    resampling design, paired arms, dependence structure and numerical-error
    diagnostics.
- **Requirement:** Reviewed economic protocol
  - **Current status:** Missing
  - **Evidence needed to release the hold:** Independent scientific acceptance
    of the completed decision problem, model, source lock and uncertainty
    analysis.

The statuses follow the accepted
[feasibility receipt](../conductor/verification/track-11-20261219/feasibility.json)
and
[economic support review](../conductor/verification/track-11-20261219/economic-support/verification.json).
The latter reconciles nine of 31 regional funded sites with Stage 1 hardening
records. Post-upgrade ratings do not reveal baseline capacity, battery
quantities or incremental cost. HWE 108 provides aggregate spending, but its
40 Queensland episode counts remain suppressed. These bounded receipts can
be used without waiting for unrelated upstream track completion.

## Source admission and rejected transfers

Every eventual input needs exact source bytes, terms, version, extraction
locator, native support, units, reference period, price year where relevant,
missing-value meaning and reviewer disposition. Reuse the existing source
lock and admission functions. Web inspection below is source discovery,
not byte acquisition or numerical admission.

- **Source inspected on 20 December 2026:** HWE 108 and matched MBSP/MNHP
  receipts already accepted in this repository
  - **Admissible present use:** Descriptive spending and intervention identity
    audit.
  - **Limit preventing an empirical input:** National/state averages are not
    local marginal costs; resource changes and benefits are absent.
- **Source inspected on 20 December 2026:**
  [IHACPA NEP 2026–27](https://www.ihacpa.gov.au/resources/national-efficient-price-determination-2026-27),
  published 11 March 2026; page updated 9 October
  - **Admissible present use:** Candidate funding-price and classification
    reference.
  - **Limit preventing an empirical input:** A price per NWAU is not a marginal
    saving per prevented PPH; neither matched NWAUs nor local avoidable costs
    are admitted. No NEP value enters this model.
- **Source inspected on 20 December 2026:**
  [MBS item 91800](https://www9.health.gov.au/mbs/fullDisplay.cfm?criteria=91800&q=91800&qt=item&type=item),
  fee edition 1 July 2026
  - **Admissible present use:** Candidate price for its precisely defined
    eligible video attendance, subject to source admission.
  - **Limit preventing an empirical input:** Aggregate GP service outcomes do
    not identify this item, modality, eligibility, actual charges or incremental
    visits. No item fee is multiplied by the current panel.
- **Source inspected on 20 December 2026:**
  [EuroQol value-set catalogue](https://euroqol.org/information-and-support/resources/value-sets/):
  Australia 3L Viney 2011, 5L Norman 2023 and Y-3L Pan 2025
  - **Admissible present use:** Identify potential version-specific scoring
    algorithms.
  - **Limit preventing an empirical input:** No corresponding patient health
    profiles, duration or validated mapping from aggregate PPH outcomes are
    admitted. No tariff is a treatment effect.
- **Source inspected on 20 December 2026:**
  [PBAC 3A.5](https://pbac.pbs.gov.au/section-3a/3a-5-health-outcomes.html) and
  [3A.6](https://pbac.pbs.gov.au/section-3a/3a-6-health-care-resource-use-and-costs.html),
  September 2016
  - **Admissible present use:** Methods for utility applicability, natural
    resource units, prices and transparent transformation.
  - **Limit preventing an empirical input:** Methods guidance supplies no
    project-specific quantities, utilities or costs.

The PBS copyright page permits limited personal reference and otherwise
reserves rights; no blanket Creative Commons licence is inferred for PBAC
material. The PAF PDF itself states CC BY 4.0 on page 2; attribution is
© State of Queensland (Queensland Treasury), 2024 Project Assessment
Framework. EuroQol tariff and instrument permissions must be assessed
separately before use. This contribution redistributes no source snapshots,
tariff code or raw statistical rows.
[PBS terms](https://www.pbs.gov.au/general/copyright)

An age-standardised rate multiplied by the actual resident population does
not reconstruct observed admissions. Admission-based costing needs compatible
counts or age-specific quantities and a justified aggregation. Do not recover
suppressed cells, sum overlapping outcome totals, pool incompatible editions
or assume service-location outcomes describe usual-residence exposure.

Healthcare savings require evidence of resources released or redeployed and
their valuation. Reduced bed days alone do not establish cash savings.
Observed access or additional visits may increase costs; do not force their
sign. Patient travel savings require an identified change in journeys and
appropriate valuation, not merely a modelled shortest route.

## Minimum calculation and reuse boundary

Once admitted, the first model should be a paired cost-consequence
calculation over the accepted observation horizon. For each resource and
period, value the matched strategy quantities at compatible prices and apply
the declared timing and discount factors. Retain cost components and outcome
units. Keep quantities and prices paired when they are dependent.

Cost per health event is eligible only if the event effect, scale and cost
basis are defensible. QALYs require observed or validated mapped health
profiles and time at utility; fewer admissions alone supplies neither.
Only then calculate incremental QALYs. Net monetary benefit requires an
independently accepted effect unit and an explicit compatible threshold; a
QALY threshold requires admitted QALYs. Keep
willingness-to-pay values explicit, with AUD year and effect unit; no policy
threshold is assumed. Report the ratio of expected incremental cost to
expected incremental effect only when that ratio is interpretable.
Never average draw-wise ICERs. A zero denominator is undefined; signed
costs and effects require dominance or trade-off interpretation.

Reuse `tools/economic_support.py` for its existing source and fictional
accounting checks. Its fixed fictional example is not an empirical modelling
engine. Reuse the qualified ModernDiD bridge for eligible causal estimation.
No additional estimator or model engine is introduced by this protocol.

The reviewed library candidate is
[voiage](https://github.com/edithatogo/voiage/tree/d1ce48feee46b71f7c5025a47b25090919bd93c9),
Apache-2.0, for conditional use of its existing net-benefit, acceptability and
VOI functions. Its current Python package requires at least 3.15.2, whereas
this repository declares 3.15.1. It is not installed or qualified here.
Resolve the runtime and exact API in an isolated, pinned qualification before
adoption. Do not copy its numerical algorithms into this repository.

[pyhero at the inspected revision](https://github.com/edithatogo/pyhero/blob/2b17302dd0d2eb8bdc9a63bea3aac8df56a5429b/README.md)
was screened out: its README calls it alpha and not production-ready
and leaves licensing unresolved.
[Kairos at the inspected revision](https://github.com/edithatogo/kairos/blob/f6ec87fba2d95da4e5fc6fca7d69107fda1cf22d/README.md)
supplies simulation mechanisms,
with valuation assigned to the application; no DES or ABM requirement is
established here. These are candidate assessments, not acceptance of any
library's numerical claims.

## Sensitivity, uncertainty and decision outputs

Deterministic sensitivity analyses will vary evidenced parameter limits,
admissible source choices, horizon, discount convention, cost components,
capital residual value and causal-design sensitivities. Preserve coherent
parameter groups where changing one alone would violate a dependency.
Evidence-free ranges cannot replace unknown inputs.

PSA requires a justified joint uncertainty model. Preserve the same draw
identity across strategies, time, effects, resource quantities, prices and
utilities. Maintain dependence from common clusters or shared sources.
Do not independently permute effects and costs, equate unsupported bounds
with a uniform distribution or substitute the existing fictional states.
Specify the seed, draw count, effective sample size where relevant,
convergence criterion and Monte Carlo error before execution.

```mermaid
flowchart TD
    E["Admitted effects and economic inputs"] --> G{"Scientific protocol accepted?"}
    G -->|No| H["Null outputs and named evidence holds"]
    G -->|Yes| J["Paired joint uncertainty draws"]
    J --> C["Incremental costs and compatible effects"]
    C --> P["Cost-effectiveness plane"]
    C --> N["Net benefit over declared thresholds"]
    N --> A["Acceptability curves and expected-net-benefit choice"]
    N --> V{"Decision uncertainty model supports VOI?"}
    V -->|Yes| I["Qualified EVPI and supported extensions"]
    V -->|No| U["VOI remains unavailable"]
```

The cost-effectiveness plane retains every finite admitted paired draw,
its quadrants, units and the point estimate. CEACs describe threshold-specific
uncertainty under the declared statistical model; distinguish posterior
probabilities from bootstrap frequencies. Specify treatment of exact ties.
The preferred strategy maximises expected net benefit, not the largest CEAC
probability. An acceptability frontier may report the chosen strategy's
probability of being optimal.

EVPI is the expected maximum net benefit minus the maximum expected net
benefit over the same strategies and joint draws. Report per-person or
population scaling explicitly, including the evidence horizon and future
eligible population. Missing uncertainty is not zero EVPI. A sampling
distribution is not automatically a posterior suitable for a decision
analysis; justify that interpretation before any VOI calculation.

EVPPI requires identified parameter groups and conditional distributions.
EVSI additionally requires a specified future study, sampling model,
posterior update and sample size. Net benefit of sampling also needs study
cost and implementation timing. Do not derive EVPPI or EVSI from an
unconditional CEAC or a nominal sample size alone. Use qualified existing
library methods after verifying these contracts.

## Review and reproducibility

Independent review must reconcile the source identities, relevant extraction
cells, quantity/price multiplication, timing, paired draws, scale and
suppression. Check constant-cost offsets, strategy relabelling, deterministic
limits and an independent small finite-distribution oracle for whichever
library methods are actually selected. Validate exported numerical tables
and rendered figures against the underlying paired samples.

Retain the source lock, exact protocol version and approval, code and runtime
identities, input/output hashes, failed attempts, commands and numerical
tolerances. A passing software example or correct Mermaid syntax is not
scientific model acceptance. Receipt byte identity, native execution,
independent scientific review and publication permission remain separate.

At this preparation freeze, incremental costs, effects, QALYs, ICERs, net
monetary benefit, CEAC values and VOI are all unavailable. This records
non-estimability, not absence of benefit or evidence of no effect.
