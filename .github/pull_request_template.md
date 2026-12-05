## What this changes
<!-- One or two sentences. Link the issue: Closes #… -->

## How I checked it
- [ ] `pytest` passes locally
- [ ] I ran `streamlit run app/Home.py` and clicked through the page(s) I touched
- [ ] Screenshot attached if the UI changed

## Rules check
- [ ] Synthetic data only. No real patient data, and none requested
- [ ] New numbers live in `config/settings.yaml`, not in the code
- [ ] New assumptions are in `docs/assumptions.md` (marked "ASSUMPTION — unsourced" if they are)
- [ ] Flagging is still rule-based and still never changes queue position
- [ ] New charts carry the "Synthetic data — illustrative only" label
