# WaitWatch NI

**Patients on Northern Ireland hospital waiting lists report how they're doing while they wait. Simple rules flag meaningful decline for GP review, and an equity dashboard checks that nobody is quietly left out.**

**▶ Live demo: [luke-zhang-cs-py.github.io/Health-Symtomps-checking/](https://luke-zhang-cs-py.github.io/Health-Symtomps-checking/)**. It runs in your browser with nothing to install. The first load takes 20–60 seconds.

> ⚠️ **Hackathon prototype. ALL DATA IS SYNTHETIC.** No real patient data is used, stored or requested, and please don't add any. Every threshold and population figure is a placeholder (see [`docs/assumptions.md`](docs/assumptions.md)).

## Pitch summary

**Problem.** People can wait a long time for planned treatment such as a hip or knee replacement, and some get much worse while they wait. Nobody routinely asks how they are, so decline is noticed late or not at all.

**What we built.** The app has two tabs: **For patients** and **For GPs**.

1. **Health check (for anyone)**: a 7-part survey covering a 0–10 pain slider, age/gender/weight/height, prior conditions, activity/smoking/alcohol, symptoms and their effect on work and life, how long it has lasted, and extra notes. It returns a simple report with a **severity score out of 100**, what to do next, and the **top 3 possible conditions** to ask about. Red-flag symptoms (e.g. chest pain) trigger an urgent warning. The GP tab lists every report, most severe first. All rule-based; see [`docs/health_check.md`](docs/health_check.md).
1. **Patient check-in**: a 12-question function questionnaire by web or SMS (with phone and pharmacy as other channels), in English or Polish, every 12 weeks. Patients can also send one extra *"I'm getting worse"* report a month.
2. **Transparent, rule-based flagging**: a flag fires on a big enough fall from the patient's own baseline, or a very low score. Unreliable-looking answers go to a person first. No AI.
3. **GP summary**: one page per flagged patient showing trend, change from baseline and weeks waited, with confirm / not confirm buttons.
4. **Equity dashboard**: check-ins, flag rate and GP confirmation rate by deprivation quintile.
5. **Simulation**: 20,000 synthetic patients over two years, comparing check-ins ON and OFF, with sliders and a sensitivity grid.

**The guardrail that matters:** *a flag never changes anyone's place in the queue.* It only creates a GP review item marked pending, confirmed or not confirmed.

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

The app opens at http://localhost:8501. Synthetic data is generated in memory from the seed in `config/settings.yaml`, so there's nothing to download or set up.

Other commands:

```bash
pytest                                  # run all tests (about 5 seconds)
python -m waitwatch.synthetic           # write the synthetic sample to data/*.csv (optional)
python scripts/build_site.py            # build the GitHub Pages site into _site/ (optional)
python -m http.server -d _site 8000     # ...and preview it at http://localhost:8000
```

### A 2-minute demo

The navigation bar at the top has an **Overview** page, a **For patients** menu and a **For GPs** menu.

1. **Health check** (For patients): click **Fill in example answers**, then **See my report**. You get a severity score out of 100, next steps and the top 3 possible conditions. Then open **Health check reports** (For GPs): your report is in the list next to three synthetic ones. The red-flag example (chest tightness) is at the top.
1. **Patient check-in**: pick a demo patient, answer mostly "A lot" and send. A big sudden fall goes to *human review* first (implausible jump). Send the same answers again and the patient is **flagged**. Try **Polski** and the **SMS** tab.
2. **GP summary**: the patient you just flagged is at the top, marked *NEW this session*. Look at the trend and the item changes, then click **Confirm deterioration**.
3. **Equity dashboard**: flag rate against confirmation rate by quintile, and what each pattern might mean.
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
  pages/2_GP_Summary.py      one page per flagged patient
  pages/3_Equity_Dashboard.py
  pages/4_Simulation.py
waitwatch/                   all logic lives here (no Streamlit), so it can be tested
  questionnaire.py           placeholder 12-item questionnaire, scored 0–48 (higher = better)
  health_check.py            health-check severity score (0–100) + top 3 possible conditions, rule-based
  flagging.py                deterministic rules: no ML, no LLM
  synthetic.py               seeded synthetic patient generator
  simulation.py              two-year forward simulation, check-ins ON vs OFF
  config.py                  loads config/settings.yaml
config/settings.yaml         EVERY tunable number
config/conditions.yaml       health-check symptom list and possible-conditions table
docs/
  overview.md                project overview
  flagging_logic.md          every rule in plain English (for the pitch Q&A)
  health_check.md            how the health check scores answers and picks possible conditions
  assumptions.md             every assumption, its value and its source
site/index.html              GitHub Pages page that runs the app in the browser (stlite)
scripts/build_site.py        builds the Pages site into _site/ (run by .github/workflows/pages.yml)
tests/                       pytest: flagging rules, synthetic data, simulation, page smoke tests, site build
data/                        generated files (gitignored except data/sample/)
```

## Key design decisions

- **Rule-based flagging only.** See [`docs/flagging_logic.md`](docs/flagging_logic.md). The thresholds are in `config/settings.yaml`.
- **Placeholder questionnaire.** It is *not* the Oxford Hip/Knee Score (licensed). To swap it, follow the steps at the top of `waitwatch/questionnaire.py`.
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
| Flagging rules + tests | ✅ done |
| Synthetic generator + tests | ✅ done |
| Patient / GP / Equity / Simulation pages | ✅ working prototype |
| Docs: flagging logic, assumptions | ✅ first draft |
| Sourced figures for placeholders | ❌ TODO, see `docs/assumptions.md` |
| Polish translation checked by a native speaker | ❌ TODO |
| `docs/overview.md` | ❌ TODO (paste in) |

## License

MIT. See [LICENSE](LICENSE).
