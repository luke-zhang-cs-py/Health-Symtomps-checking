# WaitWatch NI

**Patients in Northern Ireland check their symptoms and tell us how they are while they wait for hospital treatment. GP practices get the reports triaged by severity, with patients who are getting worse flagged for review. Open statistics show everyone the same numbers. Every rule is simple and published.**

**▶ Live demo: [luke-zhang-cs-py.github.io/Health-Symtomps-checking/](https://luke-zhang-cs-py.github.io/Health-Symtomps-checking/)**. It runs in your browser with nothing to install. The first load takes 20–60 seconds.

> ⚠️ **Hackathon prototype. ALL DATA IS SYNTHETIC.** No real patient data is used, stored or requested, and please don't add any. Every threshold and population figure is a placeholder (see [`docs/assumptions.md`](docs/assumptions.md)).

## Pitch summary

**Problem.** People can wait a long time for planned treatment such as a hip or knee replacement, and some get much worse while they wait. Nobody routinely asks how they are, so decline is noticed late or not at all.

**What we built.** A website with a clearly marked section for **patients and the public**, a section for **GP practice staff**, and **open statistics** for everyone. The start page has a coloured section for each (patients blue, GPs purple, statistics black), with boxes at the top that jump to each one, and each section lists what's there by what you need to do.

For patients:

- **Health check**: a 7-part survey (pain 0–10, age/gender/weight/height, prior conditions, lifestyle, symptoms and their effect, how long, notes). The patient gets a report in plain words: a **severity score out of 100**, what to do next, and the top 3 possible conditions to ask about. Red-flag symptoms tell them to call 999. The same report lands in the GP inbox in the practice's wording.
- **Waiting-list check-in**: 12 questions every 12 weeks, by web or SMS (phone and pharmacy are other channels), in English or Polish, plus one "I'm getting worse" report a month.

For GP practices:

1. **Practice dashboard**: what is waiting today. It shows health checks to review, unreviewed red flags (named at the top) and waiting-list flags pending review.
2. **Health check reports**: the inbox of patients' health checks. Each one covers pain (0–10), age/gender/weight/height, prior conditions, activity/smoking/alcohol, symptoms and their effect on work and life, how long, and notes. Each report gets a **severity score out of 100**, a suggested action and the **top 3 possible conditions** to consider. Red flags come first, and staff record a decision for each report. All rule-based; see [`docs/health_check.md`](docs/health_check.md).
3. **Waiting-list flags**: one page per patient on a hospital waiting list whose 12-question check-ins suggest decline. It shows the trend, change from baseline and weeks waited, with confirm / not confirm buttons. A flag fires on a big enough fall from the patient's own baseline, or a very low score. Unreliable-looking answers go to a person first. No AI.
4. **Equity dashboard**: check-ins, flag rate and GP confirmation rate by deprivation quintile.
5. **Simulation**: 20,000 synthetic patients over two years, comparing check-ins ON and OFF, with sliders and a sensitivity grid.

For everyone: **open statistics** on the start page: the waiting list, check-ins, what the rules decided, what GPs decided, health checks, fairness by deprivation quintile, the simulation's headline, how far each number can be trusted, and a CSV of every figure. Patients see exactly the figures GPs see.

The synthetic health checks and waiting-list check-ins are joined by anything you send from the patient pages in your browser session.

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

1. **Start page**: three boxes at the top jump to the patient section, the GP section and the open statistics.
1. **Health check** (For patients): click **Fill in example answers**, then **See my report**. Note the plain wording ("What to do next") and the ref it gets, HC-S001.
1. **Waiting-list check-in** (For patients): pick a demo patient, answer mostly "A lot" and send. A big sudden fall goes to *human review* first. Send the same answers again and the patient is **flagged**. Try **Polski** and the **SMS** tab.
1. **Practice dashboard**: the counts at the top, and the red banner naming the unreviewed red-flag health checks.
2. **Health check reports**: HC-S001 from step 2 is in the inbox, now in the practice's wording ("Suggested action"). The chest-tightness case (HC-0003) is near the top. Open it to see the score, the urgent action and the top 3 possible conditions. Pick **Same-day appointment** and watch "To review" drop. Try **Red flags only** and **Hide reviewed**.
3. **Waiting-list flags**: the patient you just flagged is at the top, marked *NEW this session*. Or pick another flagged patient. Look at the trend and the item changes, then click **Confirm deterioration**.
4. **Equity dashboard**: flag rate against confirmation rate by quintile, and what each pattern might mean.
5. **Simulation**: move the sliders (try halving the response rate) and look at the sensitivity grid.

Everything you send or decide lives only in your browser session. Use "Reset demo" on the check-in page to start again.

## What's where

```
app/
  Home.py                    entry point: top navigation with "For patients" and "For GPs" menus
  overview.py                start page: patient section, GP section and open statistics
  practice_dashboard.py      GP practice dashboard: what's waiting, links to each tool
  pages/0_Health_Check.py    health-check survey + report in patient wording (patients)
  pages/1_Patient_Checkin.py waiting-list check-in: web form + simulated SMS, EN/PL (patients)
  common.py                  shared page helpers (data, chart labels, EN/PL text, health-check report)
  govstyle.py                public-sector look: header, phase banner, footer, CSS
  pages/5_Health_Check_Reports.py  health-check inbox, red flags first, with decisions
  pages/2_GP_Summary.py      waiting-list flags: one page per flagged patient
  pages/3_Equity_Dashboard.py
  pages/4_Simulation.py
waitwatch/                   all logic lives here (no Streamlit), so it can be tested
  questionnaire.py           placeholder 12-item questionnaire, scored 0–48 (higher = better)
  health_check.py            health-check severity score (0–100), top 3 possible conditions, synthetic inbox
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
| Health check inbox, reports and decisions + tests | ✅ working prototype |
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
