"""Build the GitHub Pages site: the Streamlit app running in the browser via stlite.

GitHub Pages only serves static files, so the site runs the real app with
stlite (Streamlit on Pyodide). This script copies the app's source into
_site/ next to site/index.html and writes _site/files.json, which tells
index.html which files to load and which packages to install.

    python scripts/build_site.py            # writes _site/ for the site root "/"
    python -m http.server -d _site 8000     # preview at http://localhost:8000

On GitHub Pages the site lives under /<repo>/, so the workflow passes
--base-path with that path.

The Pages workflow (.github/workflows/pages.yml) runs this on every push to main.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT = REPO_ROOT / "_site"
ENTRYPOINT = "app/Home.py"

# What the app needs at runtime. Tests, data/ and docs/ are left out.
SOURCE_GLOBS = ["app/**/*.py", "waitwatch/**/*.py", "config/*.yaml"]

# Streamlit is bundled with stlite; pytest is only for tests.
SKIP_REQUIREMENTS = {"streamlit", "pytest"}


def runtime_requirements() -> list[str]:
    """Package names from requirements.txt, minus the ones stlite doesn't need.

    Version pins are dropped: Pyodide ships its own builds of pandas, numpy
    and pyyaml, and pinning against those makes installs fail.
    """
    reqs = []
    for line in (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name = re.split(r"[<>=!~\[; ]", line, maxsplit=1)[0]
        if name.lower() not in SKIP_REQUIREMENTS:
            reqs.append(name)
    return reqs


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-path", default="/", help='URL path the site is served from, e.g. "/WaitWatch-NI/"')
    parser.add_argument("--out", type=Path, default=OUT, help="output folder (default: _site/)")
    args = parser.parse_args(argv)
    base = "/" + args.base_path.strip().strip("/") + "/" if args.base_path.strip().strip("/") else "/"
    out = args.out

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    files = sorted(
        {p.relative_to(REPO_ROOT).as_posix() for g in SOURCE_GLOBS for p in REPO_ROOT.glob(g) if "__pycache__" not in p.parts}
    )
    for rel in files:
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, dest)

    page = (REPO_ROOT / "site" / "index.html").read_text(encoding="utf-8").replace("__BASE_PATH__", base)
    (out / "index.html").write_text(page, encoding="utf-8")
    # Pages are URLs like /Simulation that don't exist as files. GitHub Pages
    # serves 404.html for those, so a reload or shared link still opens the app.
    (out / "404.html").write_text(page, encoding="utf-8")
    (out / ".nojekyll").touch()  # serve files as-is
    # A fingerprint of every source file. index.html appends it to each file's URL,
    # so after a deploy the browser can't mix cached old files with new ones
    # (GitHub Pages lets browsers cache files for 10 minutes).
    digest = hashlib.sha256()
    for rel in files:
        digest.update(rel.encode("utf-8") + b"\0" + (REPO_ROOT / rel).read_bytes())
    version = digest.hexdigest()[:12]
    manifest = {"entrypoint": ENTRYPOINT, "version": version, "requirements": runtime_requirements(), "files": files}
    (out / "files.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {out} for {base} ({len(files)} source files, requirements: {', '.join(manifest['requirements'])})")


if __name__ == "__main__":
    main()
