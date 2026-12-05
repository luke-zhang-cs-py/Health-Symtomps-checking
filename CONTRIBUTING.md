# Contributing to WaitWatch NI

This is for a hackathon team of 4–6 people with mixed coding experience. If something here is unclear, ask in the team chat. Please don't guess.

## The three hard rules

1. **Synthetic data only.** Never add real patient data, and never ask anyone for it. That includes screenshots from real systems.
2. **Scoring is deterministic and never changes waiting-list position.** No ML or LLM in `waitwatch/scoring.py` or `waitwatch/flagging.py`. A flag puts the patient on the GP review list and nothing else. The red-flag override must stay hard-coded, and deprivation must never be an input to the GP queue ranking (tests check both).
3. **Numbers go in `config/`** (`settings.yaml`, or `questionnaire.yaml` for anything about the questions). Each new number also gets a line in `docs/assumptions.md` giving its source, or "ASSUMPTION — unsourced".

## Branches

- `main` is protected and **always demo-ready**. Nobody pushes to it directly.
- Every merge to `main` redeploys the [live demo](https://luke-zhang-cs-py.github.io/Health-Symtomps-checking/) within a couple of minutes (the `pages` workflow), so a broken `main` means a broken demo.
- Do all work on a feature branch named `feature/<page-or-module>`, for example:
  - `feature/patient-checkin`
  - `feature/gp-summary`
  - `feature/equity-dashboard`
  - `feature/simulation`
  - `feature/docs-pitch`
  - `feature/flagging` (core logic: talk to the team first)

```bash
git checkout main
git pull
git checkout -b feature/gp-summary
# ...make changes...
pytest
git add -A
git commit -m "GP summary: show change from baseline"
git push -u origin feature/gp-summary
```

Then open a Pull Request (PR) on GitHub.

## Pull requests

- **Keep PRs small.** One page or one idea per PR, ideally under ~300 changed lines. Small PRs get reviewed quickly.
- **One reviewer** approves before merging. Any teammate can review.
- **Tests must pass.** GitHub Actions runs `pytest` on every push and PR, and you can't merge while it's red.
- Fill in the PR template checklist.
- Merge with "Squash and merge". Delete the branch afterwards.
- If `main` moved while you were working, run `git pull origin main` on your branch, fix any conflicts, and push again.

## Who owns what (suggested)

| Area | Files | Owner |
|---|---|---|
| Patient page + question bank | `app/pages/1_Patient_Checkin.py`, `config/questionnaire.yaml` | _name_ |
| GP worklist + patient review | `app/pages/00_Worklist.py`, `app/pages/2_GP_Summary.py`, `app/pages/6_Activity_Log.py`, `waitwatch/advocacy.py` | _name_ |
| Equity dashboard | `app/pages/3_Equity_Dashboard.py` | _name_ |
| Simulation | `app/pages/4_Simulation.py`, `waitwatch/simulation.py` | _name_ |
| Health check | `app/pages/0_Health_Check.py`, `app/pages/5_Health_Check_Reports.py`, `waitwatch/health_check.py`, `config/conditions.yaml` | _name_ |
| Docs / pitch | `README.md`, `docs/`, `app/Home.py`, `app/overview.py` | _name_ |

Core logic (`waitwatch/scoring.py`, `waitwatch/question_bank.py`, `waitwatch/synthetic.py`, `waitwatch/flagging.py`, `config/settings.yaml`) is shared. Changes there need a reviewer who isn't the author **and** a heads-up in the team chat, because every page depends on it.

"Owner" means you are the go-to person and the reviewer of last resort. It doesn't mean nobody else may touch the file.

## Running things

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                             # all tests
streamlit run app/Home.py          # the app, at http://localhost:8501
python -m waitwatch.synthetic      # optional: write synthetic CSVs to data/
```

## Style

- Plain English docstrings on every function: what it does and why, written for someone who doesn't code much.
- Name things for what they mean (`weeks_waited`, not `ww`).
- Pages hold layout only. Put logic in `waitwatch/` so it can be tested.
- Label every chart "Synthetic data — illustrative only" (use `common.label_chart(fig)`).
