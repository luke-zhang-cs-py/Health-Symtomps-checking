# How the scoring engine decides (v2)

A plain-English walkthrough of [`waitwatch/scoring.py`](../waitwatch/scoring.py), written so anyone on the team can explain it in a 6-minute Q&A. Every number below is set in `config/questionnaire.yaml` or `config/settings.yaml`, and every one is a placeholder until sourced (see [`assumptions.md`](assumptions.md)).

## The 30-second version

> After each check-in, we first ask: **did they report a warning sign?** If yes, we tell them to get help today, and stop.
> Otherwise we turn their answers into scores from 0 to 100 (higher = worse) and ask four questions:
> **Have they changed by more than measurement noise? Is the trend going the wrong way? How much is it affecting daily life? Do they need more medication?**
> Those four combine into a **deterioration index**. High index → flag for GP review. Answers that contradict themselves → a person checks first.
> **No AI, no hidden weights, and nothing here ever moves anyone on the hospital waiting list.**

## The five possible outcomes

| Outcome | What it means | What happens |
|---|---|---|
| **URGENT_SELF_REFER** | A red-flag question was answered "yes" | The patient sees *"Contact your GP today or call 999 / go to ED if severe."* at once. Nothing else is scored. |
| **HUMAN_CHECK** | The answers look unreliable | A person checks with the patient before anything else happens. This is not a flag. |
| **FLAG_FOR_REVIEW** | Meaningful deterioration | The patient joins their GP's review queue. |
| **MONITOR** | Early signs of change | Recorded and watched more closely. No GP action yet. |
| **STABLE** | No meaningful change | Nothing to do. |

Every outcome comes with a list of plain-English reasons, which the GP sees.

## The steps, in order

### Step 1: Red flags always win

Each specialty has 1–2 warning-sign questions (for example "sudden loss of vision"), asked first. **If any answer is "yes", the result is URGENT_SELF_REFER and the engine stops.**

This check reads no settings at all, so no configuration change can switch it off. Tests feed it hostile settings (impossible thresholds, a made-up `red_flag_override: false`) and it still returns URGENT_SELF_REFER every time.

### Step 2: Turn answers into domain scores (0–100, higher = worse)

Questions come on different scales: 0–10, 1–5, 0–3, yes/no. To compare them, each answer becomes a fraction from 0 (best) to 1 (worst):

> fraction = (answer − lowest possible) ÷ (highest possible − lowest possible)

So "3" on a 1–5 scale becomes (3 − 1) ÷ (5 − 1) = 0.5. If a question is "higher is better", the fraction is flipped. A **domain score** is the average fraction of its questions × 100.

### Step 3: Composite score

The **composite** is a weighted average of the seven domain scores: pain 25%, daily function 25%, condition-specific symptoms 20%, sleep 10%, mood 10%, overall change 5%, medication 5%. The weights must add up to exactly 1; if they don't, the app refuses to start and says which weights are wrong.

### Step 4: Is this answer believable? (→ HUMAN_CHECK)

Before deciding anything clinical, the engine checks the answers make sense:

- **Implausible jump:** the composite moved 35 points or more since the last check-in, up or down. Very sudden huge changes are more often a data problem than real.
- **Contradictions:** related questions far apart (for example "no limit on daily activities" but "unable to work or care for others"), or saying "better" while the composite rose 20+ points.

Two or more contradictions, or one implausible jump, gives HUMAN_CHECK. One contradiction alone is allowed, because real lives are uneven.

**What if the sudden change is real?** At the next check-in, the comparison is with the new score. If it's still bad, there's no "jump" any more, and the patient is flagged.

### Step 5: Reliable change, or has it changed by more than noise?

People don't answer identically every time even when nothing has changed. The **reliable change index (RCI)** asks whether a change is bigger than that everyday wobble.

> RCI = (score now − score at baseline) ÷ SEdiff, where SEdiff = SD × √(2 × (1 − r))

- **SD** is how spread out scores typically are in this domain.
- **r** is test–retest reliability: how similar two answers are when nothing has really changed (1 = identical).
- **RCI of 1.96 or more** means a change that big would happen by chance less than 1 time in 40 (one-sided). We call that **reliable deterioration**. Exactly 1.96 counts.

The 1.96 cut-off is the standard convention (Jacobson & Truax, 1991). The SD and r values for each domain are **PLACEHOLDERS** and need replacing with published figures for the instruments. Overall change and medication are single yes/no-style answers, so they get no RCI; they feed the index directly instead.

### Step 6: Trend

The **slope** is the straight line that best fits the composite score over the last 3–5 check-ins ("ordinary least squares", the line of best fit you'd draw by eye). It's reported as **points per 4 weeks**; positive means getting worse. With fewer than 3 check-ins there is no trend (shown as "—").

### Step 7: Deterioration index (0–100)

Four signals, each scaled to between 0 and 1, then weighted:

| Signal | Scaled to 0–1 as | Weight |
|---|---|---|
| Reliable change | number of reliably worse domains ÷ 2 (capped at 1) | 40% |
| Trend | slope ÷ 10 points per 4 weeks (0 if improving or no trend; capped at 1) | 25% |
| Functional impact | today's `daily_activity` and `work_caring`, as a 0–1 fraction | 20% |
| More medication | 1 if "yes", else 0 | 15% |

> index = 100 × (0.40 × reliable change + 0.25 × trend + 0.20 × function + 0.15 × medication)

These weights must also add up to 1.

### Step 8: The decision

1. **FLAG_FOR_REVIEW** if the index is 50 or more, **or** the composite is 80 or more (very high symptom burden, even without change).
2. Otherwise **MONITOR** if the index is 25 or more, any domain has reliably worsened, or the trend is worsening by 3+ points per 4 weeks.
3. Otherwise **STABLE**.

### Step 9: The GP's review queue

Flagged patients are listed for their GP in order of **deterioration index (highest first), then weeks waited (longest first)**.

The queue's input record holds only four fields: patient ID, status, index and weeks waited. **Deprivation, age, sex and Trust can't influence the order, because the queue never sees them.** A test checks this, and also checks that identical patients come out in the same order whatever their deprivation quintile. **The queue only decides the order a GP reviews in. It never changes anyone's position on the hospital waiting list.**

## Worked example: "Mrs A", waiting for a knee replacement

A made-up patient on the orthopaedics list. She checks in every 6 weeks and answers "no" to the red-flag question each time. These are the engine's real outputs (you can reproduce them with the code).

**Her answers** (only the ones that change matter):

| Week | Pain (0–10) | Daily activity (1–5) | Work/caring (1–5) | Mood low / interest (0–3) | Sleep (1–5) | Ortho questions (1–5 each) | Overall | More meds? |
|---|---|---|---|---|---|---|---|---|
| 0 (baseline) | 4 | 2 | 2 | 0 / 1 | 2 | all 2 | same | no |
| 6 | 4 | 2 | 2 | 1 / 0 | 2 | all 2 | same | no |
| 12 | 5 | 3 | 2 | 1 / 1 | 2 | 2, 3, 2, 3, 2 | worse | no |
| **18** | **6** | **3** | **3** | **1 / 1** | **3** | **all 3** | **worse** | **no** |
| 24 | 7 | 4 | 4 | 2 / 1 | 4 | 4, 4, 3, 4, 3 | worse | yes |

### The week-18 check-in, step by step

**1. Red flags:** "no", so we carry on.

**2. Domain scores.** For example, daily function: daily activity 3 → (3 − 1) ÷ 4 = 0.5; work/caring 3 → 0.5. Average 0.5 → **50**. Baseline was 2 and 2 → 0.25 → 25.

| Domain | Baseline | Week 18 |
|---|---|---|
| Pain | 40 | 60 |
| Daily function | 25 | 50 |
| Sleep | 25 | 50 |
| Mood | 17 | 33 |
| Condition-specific (ortho) | 25 | 50 |
| Overall change ("worse") | 50 | 100 |
| Medication ("no") | 0 | 0 |

**3. Composite:** 0.25×60 + 0.25×50 + 0.10×50 + 0.10×33 + 0.20×50 + 0.05×100 + 0.05×0 = **50.8**. The previous check-in was 39.7, so it rose 11 points.

**4. Believable?** An 11-point change is well under the 35-point limit. Daily activity and work/caring agree, and mood answers agree. She says "worse" and her scores rose, which is consistent. **No human check needed.**

**5. Reliable change** (SEdiff for daily function = 22 × √(2 × (1 − 0.85)) = 12.05):

| Domain | Change | SEdiff | RCI | Reliably worse? |
|---|---|---|---|---|
| Pain | +20 | 12.65 | 1.58 | no |
| Daily function | +25 | 12.05 | **2.07** | **yes** |
| Sleep | +25 | 17.68 | 1.41 | no |
| Mood | +17 | 15.81 | 1.05 | no |
| Condition-specific | +25 | 10.95 | **2.28** | **yes** |

**6. Trend.** Composite at weeks 0, 6, 12, 18 = 27.9, 27.9, 39.7, 50.8. The best-fit line rises **5.4 points per 4 weeks**.

**7. Deterioration index:**

| Signal | Value | Scaled | × weight | Points |
|---|---|---|---|---|
| Reliable change | 2 domains | 2 ÷ 2 = 1.00 | × 0.40 | 40.0 |
| Trend | +5.4 per 4 wks | 5.4 ÷ 10 = 0.54 | × 0.25 | 13.4 |
| Functional impact | activity 0.5, work 0.5 | 0.50 | × 0.20 | 10.0 |
| More medication | no | 0 | × 0.15 | 0.0 |
| **Index** | | | | **63** |

**8. Decision:** 63 is at or above 50 → **FLAG_FOR_REVIEW**.

**What her GP reads:**
- Deterioration index 63/100 is at or above the review threshold of 50.
- Reliably worse than baseline: daily function (RCI 2.1), condition-specific symptoms (RCI 2.3). Threshold 1.96.
- Getting worse by 5.4 points every 4 weeks over recent check-ins.
- Daily activities and work or caring are limited at 50% of the maximum.

### Her whole journey

| Week | Outcome | Why, in one line |
|---|---|---|
| 6 | STABLE | Index 5. Nothing has changed. |
| 12 | MONITOR | Index 17, but worsening by 3.9 points per 4 weeks, so worth watching. |
| 18 | **FLAG_FOR_REVIEW** | Index 63. Function and knee symptoms reliably worse, and a clear upward trend. |
| 24 | FLAG_FOR_REVIEW | Index 88. All five scored domains now reliably worse, and she needs more pain relief. |

Her flag puts her in her GP's review queue. **Her place on the hospital waiting list does not change.** Her GP decides what to do: review her pain relief, refer her for physiotherapy, or write to the hospital.

## Likely questions

- **"Why not just use a threshold on the score?"** A fixed threshold treats someone who started at 70 and someone who started at 20 the same. Reliable change compares each person with themselves, and filters out the normal wobble in answers.
- **"Why 1.96?"** It's the standard cut-off for reliable change: a change that big happens by chance less than 1 time in 40. The SD and reliability behind it are placeholders until we use the published figures for each instrument.
- **"Can someone game it?"** Exaggerating everything at once causes an implausible jump and gets a human check. Contradictory answers get a human check. And a flag doesn't jump the queue: it gets a GP to look. The equity dashboard also watches for groups with many flags that GPs don't confirm.
- **"Is the ranking fair?"** It uses deterioration and time waited only. Deprivation can't affect it, because the ranking code never receives it, and a test checks this. Equity is monitored separately on the dashboard, so the two concerns stay apart.
- **"What if they miss check-ins?"** Missed check-ins are skipped. The trend uses the check-ins that were answered, and response rates by group are on the equity dashboard.
- **"Is there any AI?"** No. Every step is arithmetic you can do with a calculator, and the same answers always give the same result.

## Where the original rules went

The first version of WaitWatch used a single 12-item, 0–48 questionnaire with simpler rules ([`flagging_logic.md`](flagging_logic.md), `waitwatch/flagging.py`). Those rules still drive the **Simulation** page. Moving the simulation onto this engine is a planned follow-up.
