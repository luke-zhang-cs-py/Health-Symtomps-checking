# data/

Everything in this folder is **synthetic**. Nothing here is, or was derived from, real patient data.

- `python -m waitwatch.synthetic` writes `patients.csv`, `checkins.csv`, `decisions.csv` and `reviews.csv` here. These files are gitignored.
- `sample/` holds a small committed sample (50 patients) so people can look at the shape of the data without running anything. Regenerate it with `python -m waitwatch.synthetic --n 50 --out data/sample`.

The app does not need these files: it generates the same synthetic data in memory from the seed in `config/settings.yaml`.
