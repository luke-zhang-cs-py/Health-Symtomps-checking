# WaitWatch NI

**Patients on Northern Ireland hospital waiting lists report how they're doing while they wait. A transparent scoring engine flags meaningful decline for GP review, red-flag answers trigger an immediate "seek care today" message, and an equity dashboard checks that nobody is quietly left out.**

**▶ Live demo: [luke-zhang-cs-py.github.io/Health-Symtomps-checking/](https://luke-zhang-cs-py.github.io/Health-Symtomps-checking/)**. It runs in your browser with nothing to install. The first load takes 20–60 seconds.

> ⚠️ **Hackathon prototype. ALL DATA IS SYNTHETIC.** No real patient data is used, stored or requested, and please don't add any. Every threshold and population figure is a placeholder (see [`docs/assumptions.md`](docs/assumptions.md)).

## Pitch summary

**Problem.** People can wait a long time for planned treatment, and some get much worse while they wait. Nobody routinely asks how they are, so decline is noticed late or not at all.

**What we built.** The app has two tabs: **For patients** and **For GPs**.

1. **Health check (for anyone)**: a 7-part survey covering a 0–10 pain slider, age/gender/weight/height, prior conditions, activity/smoking/alcohol, symptoms and their effect on work and life, how long it has lasted, and extra notes. It returns a simple report with a **severity score out of 100**, what to do next, and the **top 3 possible conditions** to ask about. Red-flag symptoms (e.g. chest pain) trigger an urgent warning. The GP tab lists every report, most severe first. All rule-based; see [`docs/health_check.md`](docs/health_check.md).
2. **Waiting-list check-in** for five specialties (orthopaedics, ENT, ophthalmology, gynaecology, gastroenterology), by web or SMS, in English or Polish. Red-flag questions come first, then an 8-item core module and 3–5 specialty questions, all defined in [`config/questionnaire.yaml`](config/questionnaire.yaml). Adding a specialty needs YAML only.
3. **Red-flag override**: any "yes" tells the patient *"Contact your GP today or call 999 / go to ED if severe."* at once and skips all other scoring. It's hard-coded and can't be switched off by config.
4. **Deterministic scoring engine** ([`waitwatch/scoring.py`](waitwatch/scoring.py)): per-domain reliable change index, trend slope, functional impact and medication combine into a 0–100 deterioration index. Contradictory or implausible answers go to a person first. No AI. Explained in [`docs/scoring_algorithm.md`](docs/scoring_algorithm.md).
5. **Waiting-list flags (GP)**: a ranked review queue (deterioration, then weeks waited; deprivation is never an input), with the reasons for every decision, RCI per domain and the trend.
6. **Equity dashboard**: response, classifications, flag rate and GP confirmation rate by deprivation quintile and by specialty.
7. **Simulation**: 20,000 synthetic orthopaedic patients over two years, comparing check-ins ON and OFF, with sliders and a sensitivity grid. It still uses the original 0–48 rules (see Status).

**The guardrail that matters:** *a flag never changes anyone's place on the hospital waiting list.* It only puts the patient on their GP's review list, marked pending, confirmed or not confirmed.

**Illustrative result (synthetic data, placeholder assumptions):** with check-ins ON, about 84% of synthetic patients who truly deteriorate are flagged. The median time until someone notices drops from about 10 weeks to about 4. The cost is extra GP reviews for patients who weren't really deteriorating, which the simulation counts. These numbers come from made-up inputs and show the *mechanism*, not a real-world effect.

## Run it

**No setup:** open the [live demo](https://luke-zhang-cs-py.github.io/Health-Symtomps-checking/). It's the same app running entirely in your browser via [stlite](https://github.com/whitphx/stlite) (Streamlit on Pyodide), so nothing you enter leaves your machine. Every merge to `main` redeploys it.

**Locally:** you need Python 3.11 or newer.

```bash
git clone <your-repo-url> waitwatch-ni
cd waitwatch-ni
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/Home.py
```

The app opens at http://localhost:8501. Synthetic data is generated in memory from the seeds in `config/settings.yaml`, so there's nothing to download or set up.

**Specialty mix from NISRA (optional):** put the NISRA outpatient waiting-time Excel file in `data/raw/` (gitignored). The generator reads its specialty counts table to set how many synthetic patients each specialty gets. Without it, or if it can't be parsed, the generator uses the placeholder shares in `config/questionnaire.yaml` and prints a warning. The live demo always uses the placeholders.

Other commands:

```bash
pytest                                  # run all tests (about 5 seconds)
python -m waitwatch.synthetic --multispecialty   # write the multi-specialty sample to data/v2_*.csv (optional)
python scripts/build_site.py            # build the GitHub Pages site into _site/ (optional)
python -m http.server -d _site 8000     # ...and preview it at http://localhost:8000
```

### A 2-minute demo

The navigation bar at the top has an **Overview** page, a **For patients** menu and a **For GPs** menu.

1. **Health check** (For patients): click **Fill in example answers**, then **See my report**. You get a severity score out of 100, next steps and the top 3 possible conditions. Then open **Health check reports** (For GPs): your report is in the list next to three synthetic ones. The red-flag example (chest tightness) is at the top.
2. **Waiting-list check-in** (For patients): pick a specialty and a demo patient. Answer the red flag "No", then answer every question at the worst level and send. A huge sudden change goes to a *human check* first (implausible jump). Send the same answers again and the patient is **flagged**. Then try answering a red flag "Yes". Try **Polski** and the **SMS** tab.
3. **Waiting-list flags** (For GPs): the patient you just flagged is in the ranked queue, marked *(new)*. Read the reasons, the RCI per domain and the trend line, then click **Confirm deterioration**.
4. **Equity dashboard** (For GPs): classifications and confirmation rate by quintile and specialty, and what the patterns might mean.
4. **Simulation**: move the sliders (try halving the response rate) and look at the sensitivity grid.

Anything you submit lives only in your browser session. Use "Reset demo" on the Patient page to start again.

## What's where

```
app/
  Home.py                    entry point: top navigation with "For patients" and "For GPs" tabs
  overview.py                start page: both patient services and the GP tools
  common.py                  shared page helpers (data, chart labels, EN/PL text, health-check report)
  govstyle.py                public-sector look: header, phase banner, footer, CSS
  pages/0_Health_Check.py    health-check survey + report (patients)
  pages/5_Health_Check_Reports.py  every health-check report, most severe first (GPs)
  pages/1_Patient_Checkin.py web form + simulated SMS, EN/PL
  pages/2_GP_Summary.py      waiting-list flags: ranked GP review queue + one page per patient
  pages/3_Equity_Dashboard.py
  pages/4_Simulation.py
waitwatch/                   all logic lives here (no Streamlit), so it can be tested
  question_bank.py           loads and validates config/questionnaire.yaml
  scoring.py                 v2 deterministic scoring engine: no ML, no LLM
  health_check.py            health-check severity score (0–100) + top 3 possible conditions, rule-based
  synthetic.py               seeded synthetic patient generators (+ NISRA specialty-mix reader)
  questionnaire.py           v1 placeholder 12-item questionnaire, 0–48 (used by the simulation)
  flagging.py                v1 rules (used by the simulation)
  simulation.py              two-year forward simulation, check-ins ON vs OFF
  config.py                  loads config/settings.yaml
config/questionnaire.yaml    the question bank: domains, core + specialty modules, red flags
config/conditions.yaml       health-check symptom list and possible-conditions table
config/settings.yaml         every other tunable number
docs/
  overview.md                project overview
  scoring_algorithm.md       the v2 engine step by step, with a worked example (for the pitch Q&A)
  questionnaire_design.md    every question, its domain and what it is modelled on
  health_check.md            how the health check scores answers and picks possible conditions
  flagging_logic.md          the v1 rules (still used by the simulation)
  assumptions.md             every assumption, its value and its source
site/index.html              GitHub Pages page that runs the app in the browser (stlite)
scripts/build_site.py        builds the Pages site into _site/ (run by .github/workflows/pages.yml)
tests/                       pytest: scoring engine, question bank, synthetic data, flagging, simulation, pages, site build
data/                        generated files (gitignored except data/sample/)
```

## Key design decisions

- **Deterministic scoring only.** See [`docs/scoring_algorithm.md`](docs/scoring_algorithm.md). Thresholds and weights are in `config/`, and weights that don't sum to 1 are rejected with a clear error.
- **Red flags always win**, and no config value can turn that off. The red flags themselves are **examples that require clinical sign-off**.
- **Fair ranking.** The GP queue sees only deterioration index and weeks waited; a test asserts deprivation is not an input.
- **Placeholder questions**, modelled on Oxford Hip/Knee, SNOT-22, VFQ-25, PHQ-2 and menorrhagia questionnaires but in our own words and not validated. See [`docs/questionnaire_design.md`](docs/questionnaire_design.md).
- **No LLM.** If one is ever added, it may only rewrite or translate the GP summary, behind a toggle, labelled "AI-generated — check before use".
- **Every chart is labelled** "Synthetic data — illustrative only".
- **Looks like a public health service, says it isn't one.** `app/govstyle.py` gives every page a UK public-sector style (service header, prototype phase banner, green start button, footer with 999 and Lifeline numbers). It uses no real government logo, crest or typeface, and every page states that this is not an official government or HSC service.

## Team workflow

`main` is protected and always demo-ready. Work on `feature/<page-or-module>` branches, keep PRs small, get one review, and make sure tests pass. Full details and suggested ownership are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Status

| Area | State |
|---|---|
| [Live demo on GitHub Pages](https://luke-zhang-cs-py.github.io/Health-Symtomps-checking/) | ✅ deploys on every merge to `main` |
| Health check survey, report and GP list + tests | ✅ working prototype |
| Clinician review of the health-check conditions table | ❌ TODO, see `docs/health_check.md` |
| Multi-specialty question bank + v2 scoring engine + tests | ✅ done |
| Synthetic generators (multi-specialty with NISRA mix; orthopaedic) + tests | ✅ done |
| Patient / GP / Equity / Simulation pages | ✅ working prototype |
| Simulation on the v2 engine | ❌ TODO (still uses the v1 0–48 rules) |
| Red flags signed off by a clinician | ❌ TODO |
| Docs: scoring algorithm, questionnaire design, assumptions | ✅ first draft |
| Sourced figures for placeholders | ❌ TODO, see `docs/assumptions.md` |
| Polish translation checked by a native speaker | ❌ TODO |
| `docs/overview.md` | ❌ TODO (paste in) |

## License

MIT. See [LICENSE](LICENSE).
