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

Health-check reports on the GP site. Full explanation in [`health_check.md`](health_check.md). The symptom weights and the conditions table are in `config/conditions.yaml`.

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

---

# v2: multi-specialty question bank and scoring engine

Used by the Patient, GP and Equity pages. The tables above (v1) still apply to the Simulation page and to the shared population settings (quintile split, Trusts, channel mix, response rates, age), which the v2 sample reuses.

## Question bank (`config/questionnaire.yaml`)

| Setting | Value | What it means | Source |
|---|---|---|---|
| Every question's wording | see `docs/questionnaire_design.md` | Placeholder questions modelled on Oxford Hip/Knee, SNOT-22, VFQ-25, PHQ-2, menorrhagia questionnaires and IBS-SSS/GSRS | ASSUMPTION — unsourced. Concepts only, not validated, not the licensed instruments. |
| Red flags | 1–2 per specialty | Warning-sign questions; any "yes" gives URGENT_SELF_REFER | **EXAMPLES — REQUIRES CLINICAL SIGN-OFF** |
| `domains.*.weight` | pain 0.25, function 0.25, specialty 0.20, sleep 0.10, mood 0.10, global 0.05, medication 0.05 | Share of the composite score (must sum to 1) | ASSUMPTION — unsourced |
| `domains.*.sd` | pain 20, function 22, sleep 25, mood 25, specialty 20 (0–100 scale) | Spread of domain scores, for the RCI | PLACEHOLDER — unsourced. TODO: replace with published SDs for each instrument. |
| `domains.*.test_retest_r` | pain 0.80, function 0.85, sleep 0.75, mood 0.80, specialty 0.85 | Test–retest reliability, for the RCI | PLACEHOLDER — unsourced. TODO: replace with published reliabilities. |
| `domains.global/medication.reliable_change` | false | No RCI for single yes/no-style answers; they feed the index directly | ASSUMPTION — unsourced |
| `specialty_modules.*.fallback_share` | 0.20 each | Specialty mix when no NISRA file is available | PLACEHOLDER — unsourced. TODO: replace with sourced figure (the NISRA file does this automatically when present). |
| `specialty_modules.*.nisra_names` | e.g. "Trauma & Orthopaedics" | Names matched in the NISRA outpatient file | ASSUMPTION: check against the actual NISRA release's specialty names. |
| `consistency_pairs` | mood_low↔mood_interest, daily_activity↔work_caring, walking_distance↔stairs, bleeding_heaviness↔flooding | Items expected to agree | ASSUMPTION — unsourced |

## Scoring engine (`config/settings.yaml`, `scoring:`)

| Setting | Value | What it means | Source |
|---|---|---|---|
| `rci_threshold` | 1.96 | RCI at or above this = reliable deterioration | Convention: Jacobson N.S. & Truax P. (1991), *J Consult Clin Psychol* 59(1):12–19. The SD and r it uses are placeholders. |
| `slope.min_checkins` / `max_checkins` | 3 / 5 | Check-ins used for the trend | ASSUMPTION — unsourced (from the project brief) |
| `slope.per_weeks` | 4 | Trend reported per 4 weeks | ASSUMPTION — unsourced (from the project brief) |
| `deterioration_index.weights` | reliable change 0.40, slope 0.25, functional impact 0.20, more medication 0.15 | Make-up of the 0–100 index (must sum to 1) | ASSUMPTION — unsourced |
| `reliable_change_domains_for_max` | 2 | Reliably worse domains for full marks on that component | ASSUMPTION — unsourced |
| `slope_for_max` | 10 points per 4 weeks | Trend for full marks on that component | ASSUMPTION — unsourced |
| `thresholds.flag_index` | 50 | Index at or above this → FLAG_FOR_REVIEW | ASSUMPTION — unsourced |
| `thresholds.monitor_index` | 25 | Index at or above this → MONITOR | ASSUMPTION — unsourced |
| `thresholds.severe_composite` | 80 | Composite at or above this → FLAG_FOR_REVIEW regardless | ASSUMPTION — unsourced |
| `thresholds.monitor_slope` | 3 points per 4 weeks | Worsening trend → at least MONITOR | ASSUMPTION — unsourced |
| `consistency.implausible_jump` | 35 composite points | Change between consecutive check-ins → HUMAN_CHECK | ASSUMPTION — unsourced |
| `consistency.pair_gap` | 0.75 (on the 0–1 scale) | Related items this far apart are inconsistent | ASSUMPTION — unsourced |
| `consistency.global_contradiction_points` | 20 | "Better" with composite up 20+, or "worse" with it down 20+ | ASSUMPTION — unsourced |
| `consistency.min_inconsistent` | 2 | This many inconsistencies → HUMAN_CHECK | ASSUMPTION — unsourced |
| Red-flag override | always on | Any red flag "yes" → URGENT_SELF_REFER | Design rule from the brief. Hard-coded, not configurable. |

## Multi-specialty synthetic sample (`config/settings.yaml`, `synthetic_v2:`)

| Setting | Value | What it means | Source |
|---|---|---|---|
| `seed` / `n_patients` | 2027 / 600 | Reproducibility and sample size | n/a |
| `checkin_interval_weeks` | 6 | Weeks between check-ins | ASSUMPTION — unsourced |
| Specialty mix | from the NISRA outpatient Excel file in `data/raw/`, else `fallback_share` | Share of patients per specialty | NISRA file when present (not committed); otherwise PLACEHOLDER |
| `sex_female_share` | 0.5 (gynaecology always female) | Sex split | PLACEHOLDER — unsourced |
| `gp_practices` | Synthetic Practice A–E (25/25/20/15/15%) | Which (fictional) GP practice each patient is registered with, for the GP worklist | PLACEHOLDER — unsourced. Fictional names. |
| `archetypes` | stable 0.55, slow worsening 0.25, sharp 0.10, noisy 0.05, exaggerator 0.05 | Patterns of change while waiting | PLACEHOLDER — unsourced |
| `baseline_severity` | mean 0.40, SD 0.13 (0–1) | Latent severity at listing | PLACEHOLDER — unsourced |
| `slow_worsening_per_week` / `sharp_worsening_per_week` | 0.004 / 0.02 | Rate of decline | PLACEHOLDER — unsourced |
| `item_noise_sd` | 0.08 | Answer-to-answer noise | PLACEHOLDER — unsourced |
| `red_flag_patient_share` | 0.02 | Patients who report a red flag once | PLACEHOLDER — unsourced (≈2% from the brief) |
| `exaggeration_prob_per_checkin` | 0.25 | How often an exaggerator answers everything at the worst level | PLACEHOLDER — unsourced |
| `gp_review.*` | completed 0.70; confirm 0.80 if truly worsening, 0.20 if not | Synthetic GP decisions | PLACEHOLDER — unsourced |

### v2 modelling assumptions (built into the code)

1. Each synthetic patient has one latent severity (0–1) that drives all their answers; items differ only by noise. Real conditions affect domains unevenly.
2. "Noisy" responders sometimes misread the scale, so related item pairs land at opposite ends. Exaggerators sometimes answer everything at the worst level.
3. "Truly worsening" (for synthetic GP confirmations) means the slow-worsening or sharp archetypes.
4. Response depends on channel only (as in v1). Red-flag questions are answered "no" except for the single red-flag check-in of the ~2% of patients who have one.

### GP portal assumptions

1. The worklist order is fixed: red flags, then FLAG_FOR_REVIEW in review-queue order (deterioration index, then weeks waited), then HUMAN_CHECK, then MONITOR (hidden by default). ASSUMPTION — unsourced; deprivation, age, sex and Trust are never used.
2. A patient leaves the worklist once the GP records any action this session, or their review item already has a decision. ASSUMPTION — unsourced.
3. The letter to the hospital is a template for the GP to edit. It asks the hospital team to *review* clinical priority and says prioritisation stays with them. Its wording has not been reviewed by clinicians or hospital booking teams. TODO.
