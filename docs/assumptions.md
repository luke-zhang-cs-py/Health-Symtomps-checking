# Assumptions

Every number the prototype depends on, its current value, and its source. All values live in `config/settings.yaml`. **If you change one there, update this table in the same PR.**

**No figure here is a real statistic.** Nothing is sourced yet. Every row is either:

- **PLACEHOLDER — unsourced**: a made-up population figure so the prototype runs. TODO: replace with a sourced figure.
- **ASSUMPTION — unsourced**: a design choice the team made.

When you source a value, replace the label with the citation (author, title, year, table/page, link) and the date you checked it.

## Questionnaire and flagging

| Setting (`settings.yaml`) | Value | What it means | Source |
|---|---|---|---|
| `questionnaire` (whole instrument) | 12 items, 0–4 each, total 0–48, higher = better | Placeholder function questionnaire written by the team | ASSUMPTION — unsourced. Not validated. Not the Oxford Hip/Knee Score (licensed). |
| `questionnaire.related_pairs` | rest↔sleep, walk_home↔walk_outside, stairs↔chair, washing↔socks, household↔shopping | Item pairs expected to agree, used by the consistency check | ASSUMPTION — unsourced |
| `flagging.drop_threshold` | 8 points | Flag if score falls this far below baseline | ASSUMPTION — unsourced. Should come from the chosen instrument's minimal important change. |
| `flagging.absolute_threshold` | 12 points (score must be below it) | Flag if score is this low | ASSUMPTION — unsourced. Should come from the instrument's severity bands. |
| `flagging.implausible_jump` | 16 points | Change between consecutive check-ins that triggers human review | ASSUMPTION — unsourced |
| `flagging.consistency.pair_gap` | 3 points | A related pair differing by this much is inconsistent | ASSUMPTION — unsourced |
| `flagging.consistency.min_inconsistent_pairs` | 2 pairs | This many inconsistent pairs means low consistency | ASSUMPTION — unsourced |
| `flagging.extra_reports.max_per_window` / `window_days` | 1 per 30 days | Cap on extra (unscheduled) reports | ASSUMPTION — unsourced (set in the project brief) |
| `checkins.interval_weeks` | 12 weeks | Time between scheduled check-ins | ASSUMPTION — unsourced |

## Health check

The patient health check and the GP health-check inbox. Full explanation in [`health_check.md`](health_check.md). The symptom weights and the conditions table are in `config/conditions.yaml`.

| Setting | Value | What it means | Source |
|---|---|---|---|
| `health_check.max_points` | pain 30, symptoms 25, impact 20, duration 10, risk 15 | Caps on each part of the 0–100 severity score | ASSUMPTION — unsourced |
| `health_check.impact_points` | none 0, mild 6, moderate 13, severe 20 | Points for effect on work and daily life | ASSUMPTION — unsourced |
| `health_check.duration_points` | 2, 4, 6, 8, 9, 10 (under a day → over a year) | Points for how long it has lasted | ASSUMPTION — unsourced |
| `health_check.risk_points` | age 65+ 4 / 80+ 6; BMI 30+ 2 / 40+ 4 / under 18.5 2; 2 per prior condition (max 3); smoker 3; alcohol over 14 units 2; sedentary 1 | Risk-factor points | ASSUMPTION — unsourced. The 14-units line follows the UK low-risk drinking guideline; the BMI cut-offs follow the standard WHO bands. The points are made up. |
| `health_check.red_flag_floor` | 80 | Minimum score when any red-flag symptom is reported | ASSUMPTION — unsourced |
| `health_check.bands` | mild 0, moderate 25, significant 50, severe 75 | Score bands and the advice for each | ASSUMPTION — unsourced |
| `health_check.conditions` | top 3; min match 0.15; +0.10 per risk factor; ×0.5 if duration doesn't fit | How possible conditions are ranked | ASSUMPTION — unsourced |
| `health_check.synthetic` | seed 31; 27 generated + 3 hand-written reports; received over 14 days; 25% chance of one unrelated symptom | The synthetic GP inbox | n/a (synthetic demo data) |
| `conditions.yaml` symptoms and conditions | 47 symptoms (weights 1–10, 8 red flags); 24 conditions | Hand-written lookup table | ASSUMPTION — unsourced. Not validated. TODO: clinician review. |

## Synthetic population (used by the app pages and the simulation)

| Setting | Value | What it means | Source |
|---|---|---|---|
| `synthetic.seed` | 2026 | Random seed for the app's synthetic sample | n/a (reproducibility) |
| `synthetic.n_patients` | 600 | Size of the app's synthetic sample | ASSUMPTION — unsourced (kept small for speed) |
| `synthetic.as_of_date` | 2026-11-30 | "Today" in the synthetic world | n/a |
| `synthetic.max_weeks_waiting` | 156 weeks | Longest time a synthetic patient has been waiting; waits are spread evenly from 1 week up to this | PLACEHOLDER — unsourced |
| `synthetic.specialty` | orthopaedics | Only specialty modelled | Project brief |
| `synthetic.age` | mean 66, SD 11, range 18–95 | Age distribution | PLACEHOLDER — unsourced |
| `synthetic.baseline_score` | mean 22, SD 7 (0–48 scale) | Function score when joining the list | PLACEHOLDER — unsourced |
| `synthetic.quintile_distribution` | 20% each | Share of patients in each deprivation quintile (1 = most deprived) | PLACEHOLDER — unsourced. Confirm the NIMDM quintile convention. |
| `synthetic.trust_distribution` | 20% each of Belfast, Northern, South Eastern, Southern, Western | Share of patients by HSC Trust | PLACEHOLDER — unsourced |
| `synthetic.channel_mix_by_quintile` | web 30%→62% from Q1 to Q5; SMS 35%→24%; phone 20%→8%; pharmacy 15%→6% | Check-in channel by quintile | PLACEHOLDER — unsourced. The gradient is invented to exercise the equity dashboard. |
| `synthetic.response_rate_by_channel` | web 70%, SMS 75%, phone 85%, pharmacy 60% | Chance of answering a scheduled check-in | PLACEHOLDER — unsourced |
| `synthetic.weekly_deterioration_hazard_by_quintile` | 0.5% per week, every quintile | Weekly chance a stable patient starts to deteriorate | PLACEHOLDER — unsourced. Deliberately equal across quintiles so we don't invent a health gradient. |
| `synthetic.decline_points_per_week` | mean 0.40, SD 0.15 | How fast a deteriorating patient's true score falls | PLACEHOLDER — unsourced |
| `synthetic.background_drift_sd` | 0.15 points/week | Week-to-week wobble for stable patients | PLACEHOLDER — unsourced |
| `synthetic.measurement_noise_sd` | 1.5 points | Gap between true and reported score | PLACEHOLDER — unsourced |
| `synthetic.careless_response_prob` | 3% | Chance a response is random answers | PLACEHOLDER — unsourced |
| `synthetic.extra_report_weekly_prob_if_deteriorating` | 5% per week | Chance a deteriorating patient sends an extra report in a given week | PLACEHOLDER — unsourced |
| `synthetic.gp_review.completed_prob` | 70% | Share of flags the synthetic GP has already reviewed | PLACEHOLDER — unsourced |
| `synthetic.gp_review.confirm_prob_if_truly_deteriorating` | 80% | Chance a GP confirms a flag for a truly deteriorating synthetic patient | PLACEHOLDER — unsourced |
| `synthetic.gp_review.confirm_prob_if_not` | 25% | Chance a GP confirms a flag for a synthetic patient who isn't truly deteriorating | PLACEHOLDER — unsourced |

## Simulation

| Setting | Value | What it means | Source |
|---|---|---|---|
| `simulation.seed` | 7 | Random seed | n/a |
| `simulation.n_patients` | 20,000 | Synthetic orthopaedic patients | Project brief |
| `simulation.weeks` | 104 | Weeks simulated (two years) | Project brief |
| `simulation.weekly_treatment_prob` | 1% per week | Chance a patient is treated and leaves the list in a given week | PLACEHOLDER — unsourced |
| `simulation.usual_care_weekly_detection_prob` | 4% per week | Chance a deteriorated patient is noticed *without* check-ins (e.g. a GP visit) | PLACEHOLDER — unsourced. This drives the size of the ON vs OFF difference more than anything else. |
| `simulation.sensitivity.n_patients` | 5,000 | Patients per run in the sensitivity grid | ASSUMPTION — unsourced (for speed) |
| `simulation.sensitivity.deterioration_multipliers` | 0.5, 0.75, 1, 1.5, 2 | Grid of deterioration-rate multipliers | ASSUMPTION — unsourced |
| `simulation.sensitivity.response_multipliers` | 0.5, 0.75, 1, 1.25 | Grid of response-rate multipliers | ASSUMPTION — unsourced |

## Modelling assumptions (built into the code, not numbers)

These are choices about how the model works. Each is ASSUMPTION — unsourced.

1. **True deterioration** means the patient's true (unobserved) score falls at least `drop_threshold` points below their true baseline while they are still waiting. It is defined with the same threshold the flagging uses.
2. **Deterioration is one-way and linear.** Once it starts, a patient's true score falls at a constant per-patient rate until it reaches 0 or they are treated. There is no recovery.
3. **Stable patients wobble** around their baseline (a small random walk); they don't systematically improve or worsen.
4. **Treatment is random**: every patient has the same weekly chance of being treated, unrelated to clinical need or deterioration. (Real lists are not like this.)
5. **Usual care notices deterioration at a constant weekly rate** after it happens, the same for every quintile.
6. **Check-ins ON vs OFF use the same simulated patients** and random draws. OFF = only usual care notices; ON = usual care or a WaitWatch flag, whichever comes first.
7. **Response depends only on channel**, not on how unwell the patient is. Channel mix depends on quintile.
8. **Item answers** are the (noisy) total spread evenly across the 12 items, with related pairs sharing noise. Careless responses are uniformly random.
9. **Only patients whose deterioration has started send extra reports**, and the 1-per-30-days cap is applied in whole weeks (30 days ≈ 4.3 weeks, so 5 weeks apart).
10. **Baseline is measured once, at listing**, with the same measurement noise as later check-ins.

## Results that depend most on these assumptions

- The **size of the ON vs OFF difference** is driven mainly by `usual_care_weekly_detection_prob` and `checkins.interval_weeks`.
- The **number of flags without true deterioration** is driven mainly by `absolute_threshold` against the baseline score distribution, and by `measurement_noise_sd`.
- **Any difference between quintiles** comes entirely from the placeholder channel mix and response rates above.

Use the Simulation page's sliders and sensitivity grid to show how the conclusions move.
