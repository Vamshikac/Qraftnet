# Phase 5.5 BALLADEER and Astro Rescue compatibility

## Evidence and coverage

The local read-only audit scanned all 150 Attention Robots gameplay summary files in the extracted BALLADEER release. All were valid and covered 150 unique participants. Every file contained four speed, omission and commission fields and a 14-position `maxBots` array. Eighty-three files also contained all four hit fields. The 67 remaining files lacked them. The audit found no item timestamps, item outcomes or stimulus denominators in these summaries. Separate Tobii exports timestamp object observations. Those observations do not record clicks or corrections. [Dataset descriptor](https://www.nature.com/articles/s41597-026-06758-7) · [Original local audit](BALLADEER_RESEARCH.md)

Reproduce the aggregate check with the extracted release in the existing environment:

```powershell
& .\.venv\Scripts\python.exe -B scripts/audit_balladeer_robots_compatibility.py $env:BALLADEER_DATASET_DIR
```

| Field | Coverage | Medians by exported block | Observed pooled range |
| --- | ---: | --- | --- |
| `velocidadTrabajoBloque1..4` | 150 | 18.5, 20, 18.833335, 19.33333 | 3–43 |
| `omisionBloque1..4` | 150 | 1, 1, 1, 1 | 0–39 |
| `comisionBloque1..4` | 150 | 0, 1, 1, 1 | 0–17 |
| `aciertosBloque1..4` | 83 | 19, 21, 20, 20 | 1–57 |

## Triplet verification within BALLADEER

All **600 exported working-speed values** match the arithmetic means of the following `maxBots` positions within 0.001. The maximum absolute residual was **0.00000333**. Positions are one-based.

| Speed export | Positions averaged |
| --- | --- |
| Block 1 | 2, 3, 4 |
| Block 2 | 5, 6, 7 |
| Block 3 | 8, 9, 10 |
| Block 4 | 11, 12, 13 |

This is the only one of 91 fixed ordered plans that matched all four exports in all 150 files. Each ordered plan omits two positions and splits the remaining positions into consecutive triplets in their original order. Of the three contiguous 12-position windows, starting at position 1 matched all four values in zero files, position 2 matched in 150, and position 3 matched in two. Literal sums matched no complete record under any of the 91 ordered plans. All 600 speeds were within 0.001 of a multiple of one-third.

The earlier audit tested four contiguous blocks **covering all 14 positions**. Its negative result holds for that hypothesis. The new check tests four triplets covering positions 2–13. It establishes the arithmetic recorded in this release at the precision of the CSVs. It does not explain why positions 1 and 14 are excluded, what a zero means, or how the application created each position. The corresponding grouping for hit or error counts cannot be inferred from the speed identity. The bundled README labels block 1 in responses per minute, whereas the validated arithmetic is a mean of recorded positions. The meaning of the units and the exact relationship to the publication's participant-level working-speed score remain open. Treat raw `maxBots` and its triplet means as redundant for this working-speed feature family. [Audit implementation](../../scripts/audit_balladeer_robots_compatibility.py) · [Robots validation study](https://games.jmir.org/2026/1/e80441/)

## Task and protocol comparison

| Dimension | BALLADEER Attention Robots | Astro Rescue fixed-rule, schema 2 | Astro Rescue varied-rule, schema 3 |
| --- | --- | --- | --- |
| Search structure | Left-to-right row search, 14 rows of 47 published stimuli, timed row transitions | Twelve free-order 24-cell grids over four planets | Same grid and mission structure as the fixed form, with additional stimulus variants |
| Nominal scored duration | 20 seconds per row, 280 seconds scheduled. Historical CSVs lack sufficient timing to verify actual exposure. | 20 seconds per grid, 240 seconds scheduled. Completed durations come from replay. | Same scheduled timing and replay rule as the fixed form. |
| Target rule | Upright robots with exactly two arms | Two antennae plus striped belly throughout | Lumen two antennae/striped, Aqua one/plain, Ember two/plain, Nebula one/striped |
| Omission | Required target missed under Robots scoring. Eligibility beyond the final mark and treatment of corrections in the export remain unverified. | Any presented target outside the final selection after a completed grid | Same counting definition with the active planet rule |
| Commission | Incorrect nontarget selection. Final versus attempted corrections are unresolved for the CSV. | Nontarget remaining selected at deadline, with deselections replayable | Same counting definition with the active planet rule |
| Working speed | Exported mean of selected `maxBots` triplets. Historical interpretation and units remain open. | Distinct cells toggled per completed minute | Same interaction-rate calculation with separate rule provenance |
| Timing evidence | Object-level gaze timestamps exist separately. Gameplay summaries supply no stimulus onset, click, correction or block boundary timestamp. | Replayable grid-to-handler latency, selection history, breaks and timer QC | Same timing evidence, plus the stored active rule on each round event |
| Aggregation | Four numbered exported blocks. Speed alone can be reproduced from four triplets. The grouping of other scores is unknown. | Three completed grids per planet, completed-only summaries | Same grouping, but each planet also changes the target rule |

The equal nominal 20-second values describe different exposure units. Four 3-row speed triplets do not establish that only 240 seconds of Robots were presented. The archived rules, stimuli and opportunities determine exposure, independently of which rows appear in a score. [Dataset descriptor](https://www.nature.com/articles/s41597-026-06758-7) · [Robots protocol](https://games.jmir.org/2026/1/e80441/) · [Astro Rescue design](../architecture/GAME_DESIGN.md)

## Compatibility matrix

“Verified numerical equivalence” requires matching observed values under a specified operation. Its use below applies only within the historical export. No cross-game behavioural feature meets that standard.

| Feature or proposed mapping | Classification | Reason |
| --- | --- | --- |
| BALLADEER exported four speed fields ↔ means of the documented local `maxBots` triplets above | **Verified numerical equivalence**, within the release | 600 of 600 values agree within export precision. |
| Historical hits ↔ Astro hits | **Conceptually similar** | Both concern correct target selection. Eligible item sets differ and only 83 historical summaries include hits. |
| Historical omissions/commissions ↔ Astro omissions/commissions | **Conceptually similar** | Error constructs align, with different exposure definitions and unresolved historical correction handling. |
| Historical working speed ↔ Astro `interaction_rate` | **Incompatible** | Mean reached positions and distinct toggled cells per minute are different measurements. |
| Historical `maxBots` ↔ Astro unclicked cells or interaction count | **Incompatible** | Position reached has no equivalent in a free-order grid. |
| Historical gaze timestamps ↔ Astro response latencies | **Incompatible** | Object observation and browser input receipt measure different events. |
| Historical denominator-based rates and correct rejections ↔ Astro rates | **Unknown** | Historical eligible target and distractor counts and correction histories are unavailable. |
| Historical block-wise error trends ↔ planet-wise trends | **Unknown** | Historical error grouping is unverified. In schema 3, fixed mission order additionally confounds rule and time. |
| Historical CN or P ↔ Astro derived accuracy/rates | **Incompatible** | The composites depend on historical speed and error semantics, with no validated Astro counterparts. |

## Candidates for retrospective modelling

- For a **BALLADEER-only** exploratory model, use the twelve original block fields for exported speed, omissions and commissions, or compare a prespecified smaller summary of those same historical fields. Keep the exported units and note the zero-heavy error distributions. The verified arithmetic also makes `maxBots` suitable for an integrity check. It does not by itself justify adding the full array as redundant predictors.
- For a confirmed-assessment target, the 150 unique complete-feature participants include **86 yes, 45 no and 19 undetermined**. The definite-label cohort is **131**. Keep undetermined status separate, and preserve the distinction between assessment status and recruitment.
- Hits are suitable for a labelled sensitivity analysis within their observed subset. Of the 83 hit-bearing records, **58 yes, 15 no and 10 undetermined**. Hit availability differs by label. Compare against the same feature baseline on the same 73 definite participants. Avoid imputing missing hit fields, inferring them from speed, or using schema availability as a behavioural predictor.
- Keep item response timing, historical exposure rates, composite scores of unverified units, and the Astro-only metrics out of this historical feature set. Group any splits by participant and fit preprocessing only on training folds. Include prevalence and age-only controls, test age confounding and class imbalance, and report uncertainty with held-out results. No model was trained here.

## Evidence needed for transfer

1. Establish a shared prespecified outcome and matched score definitions with documented eligible stimuli and correction handling. An independent validated reference is needed for the intended research endpoint.
2. Obtain paired Robots and Astro measurements in a separately approved study. Counterbalance game and version order and standardize instructions, devices and timing. Keep schema 2 and schema 3 separate. Compare the schema 3 missions separately before aggregating, because rule changes and position in the session are linked.
3. Measure reliability, agreement and systematic difference with paired intervals. Study age, language, task familiarity, motor and visual demands, device effects, and applicability to the intended population. Test physical presentation and input timing with external instrumentation when latency matters.
4. If a common measurement is established, freeze the feature mapping and candidate model using development data. Evaluate discrimination, calibration, coverage and subgroup performance on independent, participant-disjoint Astro sessions. Retain age and prevalence controls and specify performance and abstention criteria in advance.

The published Robots study compared Robots with d2-R and reported preliminary convergence. It did not test Astro Rescue. Synthetic Astro sessions establish software and replay behaviour. They do not establish clinical validity, numerical cross-game equivalence, or model transportability. [Robots validation](https://games.jmir.org/2026/1/e80441/) · [QRAFT-Net validation strategy](../architecture/VALIDATION_STRATEGY.md)
