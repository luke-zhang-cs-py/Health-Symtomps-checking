# Questionnaire design (v2, multi-specialty)

Every question WaitWatch NI asks, which domain it feeds, what it is modelled on, and why it is there. The questions themselves live in [`config/questionnaire.yaml`](../config/questionnaire.yaml); this document explains them.

> **These are placeholder questions.** They are *modelled on* published instruments: they borrow the *concepts* those instruments measure, in our own words. They are **not** the Oxford Hip/Knee Score, SNOT-22, NEI VFQ-25, PHQ-2 or any other instrument. They have not been validated, and they must not be presented as if they were. Before real use, either licence and use the validated instrument, or validate these questions properly. The Polish wording is a first draft and needs checking by a native speaker.

## How the questionnaire is put together

Each check-in has three parts, asked in this order:

1. **Red flags** (1–2 yes/no questions for the patient's specialty). They come first so that someone with a warning sign is told to seek care before spending time on anything else.
2. **Core module** (8 questions, every patient). It covers what matters whatever the condition: pain, daily life, sleep, mood, work or caring, overall change and medication. This keeps results comparable across specialties, which the equity dashboard needs.
3. **Specialty module** (3–5 questions). It covers the symptoms specific to the condition the patient is waiting for.

It takes about 2–3 minutes, short enough to answer by text message.

### Domains

Each question belongs to one domain. Domains are scored 0–100 (higher = worse) and combined into the composite score. See [`scoring_algorithm.md`](scoring_algorithm.md).

| Domain | Composite weight | Questions |
|---|---|---|
| Pain | 0.25 | `pain_avg` |
| Daily function | 0.25 | `daily_activity`, `work_caring` |
| Sleep | 0.10 | `sleep_disruption` |
| Mood | 0.10 | `mood_low`, `mood_interest` |
| Condition-specific symptoms | 0.20 | every specialty-module question |
| Overall change | 0.05 | `global_change` |
| Medication use | 0.05 | `more_medication` |

All the weights are **ASSUMPTION — unsourced**. Pain and function carry the most weight because they are what joint, eye, ENT, gynaecology and gut conditions most often take away while people wait.

## Core module (every patient)

| ID | Question (EN) | Answers | Domain | Modelled on | Why it is here |
|---|---|---|---|---|---|
| `pain_avg` | Over the past week, what has your pain been like on average? | 0 (no pain) – 10 (worst imaginable) | Pain | Numeric pain rating scale (as used in the Brief Pain Inventory) | The most common complaint across all five specialties, and the easiest for patients to rate. |
| `daily_activity` | …how much has your condition limited your usual daily activities? | 1 Not at all – 5 Extremely | Daily function | General function items in the Oxford scores, SNOT-22 and VFQ-25 | Loss of independence is the clearest sign that waiting is doing harm. It also feeds the deterioration index directly. |
| `sleep_disruption` | …how much has your condition disturbed your sleep? | 1 Not at all – 5 Extremely | Sleep | Night-pain items (Oxford), sleep items (SNOT-22) | Poor sleep is common to every specialty and often worsens before people mention pain. |
| `mood_low` | Over the last 2 weeks, how often have you felt down, low or hopeless? | 0 Not at all – 3 Nearly every day | Mood | PHQ-2 item 1 (concept) | Long waits affect mental health. The two-question pattern of PHQ-2 is a recognised brief screen. Our wording is our own. |
| `mood_interest` | …how often have you had little interest or pleasure in doing things? | 0–3, as above | Mood | PHQ-2 item 2 (concept) | As above. Paired with `mood_low` for the consistency check. |
| `work_caring` | …how much has your condition affected your ability to work, study or care for others? | 1 Not at all – 5 Extremely | Daily function | Work/role items in condition-specific scales | Shows the wider cost of waiting (carers, jobs). Feeds the deterioration index directly. |
| `global_change` | Compared with your last check-in, is your condition better, about the same, or worse? | Better / About the same / Worse | Overall change | Patient Global Impression of Change (concept) | The patient's own view. Also used to spot contradictions: saying "better" while every score got much worse. |
| `more_medication` | Since your last check-in, have you needed more medication or pain relief for this condition? | Yes / No | Medication use | Medication-use items common to pain scales | An objective-ish sign of worsening that patients report reliably. Feeds the deterioration index directly. |

## Specialty modules

Every specialty question feeds the **condition-specific symptoms** domain.

### Orthopaedics (hip, knee, back)

Modelled on the **Oxford Hip Score / Oxford Knee Score** (concepts only; both are licensed).

| ID | Question | Answers | Why |
|---|---|---|---|
| `walking_distance` | How long can you walk before pain from your hip, knee or back becomes severe? | More than 30 min → Not at all (1–5) | Walking tolerance is central to both Oxford scores and to independence. |
| `stairs` | How much difficulty do you have going up or down a flight of stairs? | No difficulty → Unable (1–5) | A sensitive marker of joint function. Paired with `walking_distance` for the consistency check. |
| `night_pain` | How often does pain from the joint wake you at night? | Never → All the time (1–5) | Night pain is a classic sign of progression. |
| `limping` | How often do you limp when walking? | Never → All the time (1–5) | An observable sign of worsening. |
| `socks_shoes` | How much difficulty do you have putting on socks, stockings or shoes? | No difficulty → Unable (1–5) | Hip flexion and self-care. |

### Ear, nose and throat (ENT)

Modelled on **SNOT-22** (concepts only). Answers 0 (no problem) – 5 (as bad as it can be), as in SNOT-22.

| ID | Question | Why |
|---|---|---|
| `nasal_blockage` | Over the past 2 weeks, how bad has a blocked or stuffy nose been? | The core rhinology symptom. |
| `facial_pressure` | …facial pain or pressure? | Sinus disease progression. |
| `smell_taste` | …loss of smell or taste? | Strongly affects quality of life and is often under-reported. |
| `ear_fullness` | …a feeling of fullness or blockage in your ears? | Covers the ear side of ENT waiting lists. |

ENT also covers hearing and throat conditions that these four questions don't capture. **A fuller ENT module is a known gap.**

### Ophthalmology (eyes)

Modelled on the **NEI VFQ-25** (concepts only). Answers 1 (no difficulty) – 5 (unable), "because of your eyesight".

| ID | Question | Why |
|---|---|---|
| `reading` | …reading ordinary print in newspapers or on labels? | Near vision (cataract, macular disease). |
| `faces` | …recognising people you know from across a room? | Distance vision and social function. |
| `steps_dim_light` | …going down steps, stairs or kerbs in dim light or at night? | Falls risk, which matters most for older patients on cataract lists. |
| `glare` | …seeing in bright light or with oncoming headlights? | Glare is typical of worsening cataract, and affects driving. |

### Gynaecology

Modelled on **menorrhagia / heavy menstrual bleeding impact questionnaires** (concepts only).

| ID | Question | Answers | Why |
|---|---|---|---|
| `bleeding_heaviness` | During your last period, how heavy was your bleeding? | Light → Extremely heavy (1–5) | The main complaint on benign gynaecology lists. |
| `flooding` | How often do you have flooding, or leaking through pads or tampons? | Never → All the time | Flooding marks severity and risk of anaemia. Paired with `bleeding_heaviness` for the consistency check. |
| `pelvic_pain` | Over the past month, how bad has pelvic or period pain been? | None → Very severe | Covers endometriosis and fibroid pain. |
| `activities_missed` | How often have your periods or pelvic symptoms stopped you doing your usual activities? | Never → All the time | Impact on daily life. |

Bleeding questions don't apply to everyone (for example, after the menopause, where *any* bleeding is a red flag). Adding a "doesn't apply to me" answer is a known gap.

### Gastroenterology (stomach and bowel)

The brief named no instrument for gastroenterology. These questions are loosely modelled on the **IBS Symptom Severity Scale (IBS-SSS)** and the **Gastrointestinal Symptom Rating Scale (GSRS)** (concepts only).

| ID | Question | Answers | Why |
|---|---|---|---|
| `abdominal_pain` | Over the past 2 weeks, how severe has your tummy (abdominal) pain been? | None → Very severe (1–5) | The core GI symptom. |
| `bowel_urgency` | …how often have you had to rush to the toilet? | Never → All the time | Strongly affects daily life and can signal inflammatory disease. |
| `bloating` | …how much has bloating or swelling of your tummy bothered you? | Not at all → Extremely | Common and distressing. |
| `eating_reduced` | …how much have your symptoms reduced how much you can eat? | Not at all → Extremely | Links to weight loss and nutrition. |

## Red flags: EXAMPLES — REQUIRES CLINICAL SIGN-OFF

| Specialty | ID | Question | Why it is urgent |
|---|---|---|---|
| Orthopaedics | `rf_leg_weakness_back_pain` | Do you have NEW weakness, numbness or tingling in your legs together with back pain? | Possible nerve compression. Needs same-day assessment. |
| ENT | `rf_neck_lump` | Have you noticed a new lump in your neck, or a lump that is getting bigger? | Possible head and neck cancer. Needs urgent assessment. |
| Ophthalmology | `rf_sudden_vision_loss` | Have you had any sudden loss of vision, in one or both eyes? | Possible retinal detachment, vascular occlusion or stroke. An emergency. |
| Gynaecology | `rf_postmenopausal_bleeding` | If you have been through the menopause, have you had any vaginal bleeding? | Needs urgent investigation to exclude cancer. |
| Gastroenterology | `rf_weight_loss` | Have you lost weight without trying? | Possible serious underlying disease. |
| Gastroenterology | `rf_blood_in_stool` | Have you noticed blood in your stool (poo)? | Possible bowel cancer or inflammatory disease. |

A "yes" to any of these shows the patient *"Contact your GP today or call 999 / go to ED if severe."* straight away and skips all other scoring. This is hard-coded and no setting can turn it off. **A clinician must review and approve every red flag, and add missing ones, before any real use.** For example, orthopaedics may also need questions on bladder or bowel control.

## Design choices common to all questions

- **Recall periods match their source.** Most questions ask about the past week, the SNOT-22-style and mood questions about the past 2 weeks, and gynaecology about the last period or month.
- **Each question has its own direction.** Every item says whether a higher answer is worse or better, and the scoring engine flips "higher is better" items. All current items are "higher is worse", but the engine doesn't assume it.
- **Short, plain wording** (aimed at a reading age of about 11), so it works by text message and for people with low literacy.
- **Consistency pairs** (for example `daily_activity` ↔ `work_caring`) catch answers that contradict each other, such as random clicking or misreading the scale, so they go to a human check instead of a flag.

## Adding or changing a specialty

You only edit `config/questionnaire.yaml`. No code changes.

1. Add a block under `specialty_modules:` with `label`, `items` (3–5), `nisra_names`, `fallback_share` and `consistency_pairs`.
2. Add its red flags under `red_flags.by_specialty:`. An empty list is allowed, but it needs clinical sign-off either way.
3. Run `pytest`. `tests/test_question_bank.py` checks the file and explains any problem in plain English.
4. Add the new questions to this document.

A test (`test_dummy_specialty_via_yaml_only_end_to_end`) adds a made-up "dermatology" module this way and checks that it is drawn from the NISRA file, appears in the synthetic data, and is scored (red flag included).
