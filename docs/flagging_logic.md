# How WaitWatch NI flags a patient (v1 rules)

> **Note:** these are the original rules for the single 12-item, 0–48 questionnaire. The Patient, GP and Equity pages now use the v2 multi-specialty scoring engine, explained in [`scoring_algorithm.md`](scoring_algorithm.md). These v1 rules still drive the **Simulation** page.

This is the plain-English explanation of every rule, for the pitch Q&A. The code is in `waitwatch/flagging.py`, every number is in `config/settings.yaml`, and each rule has unit tests in `tests/test_flagging.py`.

**In one sentence:** a patient is flagged for GP review when their function score has fallen a lot from where they started, or is very low. Answers that look unreliable go to a person to check first.

## What it is not

- **Not machine learning, not AI.** Each rule is a single comparison you can do on paper. The same answers always give the same result.
- **Not a queue jump.** A flag never changes anyone's place on the waiting list. It creates a GP review item with one of three statuses: **pending**, **confirmed** or **not confirmed**. Nothing in the flagging code reads or writes queue position, and a test checks this.
- **Not a diagnosis.** It tells a GP "please look at this person". The GP decides.

## The score

Patients answer 12 questions about how much their hip or knee makes daily activities harder. Each answer runs from 0 (unable / extremely) to 4 (not at all), so the total runs from **0 to 48, and higher is better**.

This is a **placeholder questionnaire** written for the prototype. It is not the Oxford Hip or Knee Score, which is licensed, and it has not been validated. Swapping it out is described at the top of `waitwatch/questionnaire.py`.

The **baseline** is the score a patient gives when they join the list. Every later check-in is compared with it.

## The rules, in the order they are checked

| # | Rule | Current setting | Result |
|---|------|-----------------|--------|
| 1 | Scheduled check-in not answered | — | **missing** (recorded, nothing else happens) |
| 2 | Answers to related questions disagree | 2 or more of the 5 related pairs differ by 3+ points | **human review** |
| 3 | Score moved too far, too fast | 16+ points since the last answered check-in, up or down | **human review** |
| 4 | Fallen from baseline | 8+ points below baseline | **flag** |
| 5 | Very low score | below 12 (out of 48) | **flag** |
| — | None of the above | — | **no action** |

There is also a cap on extra reports, explained below.

### 1. Missed check-ins
A missed check-in is recorded so it shows on the GP summary and the equity dashboard. It doesn't count as good or bad news. Later check-ins are compared with the last check-in that *was* answered.

### 2. Consistency check → human review
Some questions ask about closely related things, so an honest answer should score them similarly:

- resting ↔ sleeping
- walking around the home ↔ walking outside for 15 minutes
- stairs ↔ getting up from a chair
- washing ↔ putting on socks or shoes
- household tasks ↔ shopping

If **two or more** of these pairs differ by **3 or more points** (for example, "no difficulty walking at home" but "unable to walk outside"), the answers may be random clicking or a misunderstanding. A person checks them, for example by phoning the patient, before anything else happens. One mismatched pair is allowed, because real joints do affect activities unevenly.

If we only have a total score with no item answers (for example, a phone call where only the total was written down), this check is skipped.

### 3. Implausible jump → human review
If the score changes by **16 or more points** since the last answered check-in, in either direction, it is sent for human review instead of being flagged. Very large sudden changes are more often a data problem (wrong patient, misread question) than a real change.

**What if the fall is real?** The next check-in is compared with this new low score, not the old one. So if the patient really has got much worse, the next check-in shows no jump, and rule 4 or 5 flags them. In the meantime, the human reviewer has already been in touch.

### 4. Fallen from baseline → flag
If the score is **8 or more points below baseline**, the patient is flagged. A fall of exactly 8 counts. This catches meaningful decline relative to the patient's own starting point, so someone who started with good function and has slipped badly is picked up even if their score isn't "low" in absolute terms.

### 5. Very low score → flag
If the score is **below 12** (12 itself does not count), the patient is flagged. A score of 12 is roughly "a lot of difficulty" with everything. This catches people who are in a very poor state even if they started low and haven't fallen much.

**Known side effect:** someone who joins the list already below 12 is flagged at their first check-in. That is arguably right (they are in a bad way), but it adds GP workload. The simulation counts these as "flags with no true deterioration".

### Why quality checks come before flags
If a response looks unreliable, we would rather a person checked it than send a GP a flag built on bad data. Flags that GPs keep finding to be wrong would quickly erode trust in the system.

## Extra reports and the cap

Between scheduled check-ins, a patient can send an extra *"I'm getting worse"* report. Extra reports are scored by exactly the same rules.

To stop the review queue being flooded, only **1 extra report per 30 days** is accepted:

- A report exactly 30 days after the last accepted extra report is allowed. One sent 29 days after is not.
- A report over the cap is marked **rejected**. It is not scored and cannot cause a flag, and the patient is told to contact their GP practice if worried.
- Scheduled check-ins never count towards the cap.

## After a flag

1. A GP review item is created with status **pending**. There is one per patient, from their first flag.
2. The GP sees a one-page summary: score trend, change from baseline, weeks waited, missed check-ins, and which rule fired.
3. The GP marks it **confirmed** or **not confirmed**.
4. The equity dashboard tracks flag rate and confirmation rate (confirmed ÷ all flags) by deprivation quintile:
   - **High flags, low confirmation** can suggest gaming, or thresholds that are too sensitive for that group.
   - **Low flags, high confirmation** can suggest under-reporting: people who are getting worse but not telling us.

## Likely questions

- **"Why 8 points? Why 12?"** They are placeholders (ASSUMPTION, unsourced). The real values should come from the chosen validated questionnaire's published minimal important change and severity bands. Changing one number in `config/settings.yaml` changes the whole app.
- **"Can someone game it by reporting worse?"** They can try. But a flag only gets a GP to look; it doesn't move them up the list. Extra reports are capped, inconsistent answers go to human review, and the dashboard shows groups with high flag rates and low confirmation.
- **"What about people who never check in?"** Missed check-ins are recorded, and response rates by quintile are on the equity dashboard. Phone and pharmacy channels exist for people who don't use the web or SMS. The rules can't flag someone who never answers; that is exactly why the dashboard watches for it.
- **"Is there any AI?"** No. If an LLM is ever added, it may only rewrite the GP summary into plain language or translate it, behind a toggle, with a visible "AI-generated — check before use" label. The flagging itself stays rule-based.
