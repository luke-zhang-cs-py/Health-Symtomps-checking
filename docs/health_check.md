# Health check: how the survey is scored

The **Health check** (in the *For patients* tab) is a short survey anyone can fill in. It reads every answer, including the free-text boxes, and produces a simple report:

- a **severity score out of 100**, with a band and what to do next
- the **essential information** from the survey (pain, how long, effect on daily life, age, BMI, prior conditions, lifestyle, symptoms, notes)
- the **top 3 possible conditions** to ask a pharmacist or GP about, each with the reasons it was suggested

The same report appears in the *For GPs* tab under **Health check reports**, sorted with red flags first and then by score.

> ⚠️ **This is a prototype, not a triage tool.** It doesn't diagnose anything. Every weight and every row of the conditions table is an unsourced team assumption (see [`assumptions.md`](assumptions.md#health-check)). A clinician must review it before anyone presents it as more than a demo. There is no ML or LLM: everything below is a rule you can read.

Code: [`waitwatch/health_check.py`](../waitwatch/health_check.py). Weights: `health_check:` in [`config/settings.yaml`](../config/settings.yaml). Symptoms and conditions: [`config/conditions.yaml`](../config/conditions.yaml).

## The seven questions

| # | Question | Used for |
|---|---|---|
| 1 | Pain right now, 0–10 slider | Pain points |
| 2 | Age, gender, weight, height (metric or imperial; weight and height optional) | Risk points (age, BMI); some conditions' risk factors |
| 3 | Prior health conditions (tick list + free text) | Risk points; some conditions' risk factors |
| 4 | Activity level, smoking, alcohol, other habits | Risk points; some conditions' risk factors |
| 5 | Symptoms (tap from a list grouped by body area, plus free text) and effect on work and daily life | Symptom points, impact points, red flags, condition matching |
| 6 | How long it has lasted (under a day … over a year) | Duration points; condition matching |
| 7 | Extra notes | Scanned for symptoms and red flags |

**Free text is read too.** Each symptom has a few keywords (e.g. "tight chest" → *chest pain or tightness*). If a keyword appears as a whole word in any free-text box, that symptom counts as if it had been ticked, and the report says it was "picked up from what you wrote".

## Severity score (0–100)

The score adds five parts. Each part is capped, and the caps add up to 100.

| Part | Max | How it's worked out |
|---|---|---|
| Pain | 30 | pain ÷ 10 × 30 |
| Symptoms | 25 | sum of each counted symptom's weight (1–10, in `conditions.yaml`) |
| Effect on daily life | 20 | none 0 · a little 6 · quite a lot 13 · severely 20 |
| How long | 10 | under a day 2 · 1–7 days 4 · 1–4 weeks 6 · 1–3 months 8 · 3–12 months 9 · over a year 10 |
| Risk factors | 15 | age 65+ 4 (80+ 6) · BMI 30+ 2 (40+ 4) or under 18.5 2 · 2 per prior condition (up to 3) · smoking now 3 · over 14 units of alcohol a week 2 · mostly inactive 1 |

**Red flags.** Some symptoms (chest pain, struggling to breathe, one-sided weakness or slurred speech, sudden worst-ever headache, blood in poo, new confusion, thoughts of self-harm) raise the score to **at least 80** and show an urgent message at the top of the report. For self-harm the message gives Lifeline (0808 808 8000) and Samaritans (116 123) as well as 999.

**Bands and advice.**

| Score | Band | What to do next |
|---|---|---|
| 0–24 | Mild | Self-care; a pharmacist can advise |
| 25–49 | Moderate | Pharmacist, or a routine GP appointment if it isn't improving |
| 50–74 | Significant | GP appointment in the next few days |
| 75–100 | Severe | GP practice today (or out-of-hours); 999 in an emergency |

## Top 3 possible conditions

`config/conditions.yaml` lists 24 common conditions. Each has a list of symptoms with a strength from 1 to 3. For each condition:

1. **Match** = (total strength of the symptoms the person reported) ÷ (total strength of all the condition's symptoms).
2. **+0.10 for each matching risk factor** listed for that condition (e.g. age over 50, BMI over 30, smoking, a relevant prior condition).
3. **× 0.5 if the duration doesn't fit**: a "short" condition (like a cold) reported as lasting 3+ months, or a "long" one (like osteoarthritis) reported as lasting under a week.
4. Capped at 100%. Conditions under 15% are dropped.

The three highest are shown, each with what it is, who to see, and why it was suggested ("You reported: …", "Risk factors: …"). If nothing reaches 15%, the report says there isn't enough information and points to a pharmacist or GP.

## Privacy

The survey runs entirely in the browser (on the live demo, through stlite). Answers are kept only in that browser tab's session so the GP tab can show them; nothing is saved to disk or sent anywhere, and closing the tab forgets it. The page asks people not to enter their name or anything that identifies them.

Note for the team: the repo rule is "synthetic data only, never ask anyone for real data". The survey asks a visitor about their own health, even though it never leaves their browser. Agree as a team how you want to present this before the pitch.
