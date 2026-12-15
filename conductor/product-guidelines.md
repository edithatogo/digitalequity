# Product guidelines

## Outputs that support a decision

Start each report with the research question, population and time period. Present a metric together with its denominator, unit, native geographical resolution, coverage of the evidence, uncertainty and principal limitation. Use words such as "predicted", "observed", "scenario" and "unavailable" consistently.

Map legends must distinguish No Coverage from unknown/unmeasured/not licensed. Avoid red/green-only scales. Include units, dates, scale and an explanation of suppressed cells. Provide CSV/Parquet alongside maps so the result remains inspectable from the CLI.

Never describe a coarse source as an SA1 observation after intersecting it with SA1 polygons. Never replace a missing or suppressed count with zero. Do not call a funded site operational or an estimated catchment an official retrieval boundary.

## Clinical and policy wording

The requested upload >=5 Mbps and RTT <=100 ms are a **prespecified research scenario**, not a verified universal clinical telehealth standard. Electronic prescribing, audio consultation, SMS delivery and video consultation require separate service definitions. A network tier is not a measured speed, an emergency-call result or an indoor reliability probability.

Distinguish association from causation. State who is represented by crowdsourced tests and who is absent. Do not describe disadvantage, Indigenous status or rural residence as an intrinsic cause of poor health. Explain service, infrastructure and structural factors and obtain appropriate interpretation before community-level dissemination.

## CLI experience

Commands have an explicit input manifest, output directory and offline mode. Failures identify the source/contract and a useful remedy. Partial analysis emits a structured feasibility status, never a plausible-looking fabricated value. Stdout carries machine-readable results where appropriate; progress belongs on stderr. Output ordering, seed, rounding and metric definitions are stable and documented.

The `dhe` foundation commands are implemented and qualified in Track 00. Commands described in unfinished analytical tracks remain planned until their own acceptance checks pass.
