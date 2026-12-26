# Study 03. Which information could change an investment?

**Decision.** Compare one mobile availability build for an eligible FNQ
service area with the contemporaneous trajectory without that build.
Include maintenance and competing networks in both alternatives as
applicable. Treat battery hardening as a separate future decision.
The objective is to identify what additional evidence could change a
choice under stated assumptions.

## Scenario design

Use a one-year hypothetical service cohort and constant 2026 AUD for the
initial software exercise. Enter capital costs at time zero and include
a separately stated terminal value for remaining service life. The
reference exercise sets terminal value to zero. Repeat with half the
capital cost recovered. These stress cases cannot establish asset life,
annualise construction spending or support a whole-project appraisal.
For the within-year comparison apply no discount. Longer extensions follow
the [economic protocol](../../../../docs/track-11-health-economic-protocol.md).

Use dapane to keep resource quantities, prices and payer transfers separate.
The primary perspective includes the complete project resource cost and
health-related consequences. Report Commonwealth and state cash flows
separately. For each jointly sampled scenario, write B for health value
less incremental non-capital costs plus terminal value. At capital price C,
the incremental net benefit is B − C. The break-even capital price is
E[B] when the terminal amount is independent of C. If terminal value is
rC with r below one, divide expected benefits net of other costs by
1 − r. A negative threshold rules out a positive price in that scenario.
Use a range of explicitly labelled hypothetical valuations. Do not fill
missing health values with zero.

## Information and sampling

Use voiage with the same joint draw IDs for both actions. The primary
loss is forgone expected net benefit per project. EVPI is the expected
best action value by draw less the best expected action value. Check this
against mean regret for the chosen action. Compare EVPPI for service
uptake, delivery cost and health-effect uncertainty separately using
held-out predictions. Keep dependent draws together. Never add overlapping
partial values. Reject nonfinite values and disclose sampling error.

Only assess EVSI for a specified design with an evidence-based sampling
distribution, update rule, eligible population, implementation delay and
study cost. Resolve equal expected benefits in favour of the trajectory
without the build, before and after sampling. Let V0 be the best expected
value acting now, Vd the best expected value if action waits for delay d
without information, and Sd the average over samples of the best posterior
expected value acting at d. Include all waiting consequences on a common
time origin. Exclude the research cost K from these three values.

Gross EVSI is Sd − Vd. Report the probability of a change from the
no-information action at d to the sample-informed action at d. Check
zero information, perfect information, a dominant action and the order
0 ≤ EVSI ≤ EVPI for the same delayed actions and horizon within reported
Monte Carlo uncertainty. Report unresolved checks without clipping.
The break-even study cost versus acting today is Sd − V0. Net benefit
of sampling is Sd − V0 − K. Both can be negative even with positive EVSI.

**Current decision.** Retain scenario arithmetic and threshold sensitivity
only. No eligible project price distribution, identified health effect or
costed observation design has been admitted. Formal empirical EVSI and
net sampling benefit are unavailable. Prioritise verifiable service dates
and compatible outcomes before precision gains in secondary cost inputs.
