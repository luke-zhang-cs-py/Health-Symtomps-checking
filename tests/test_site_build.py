"""The GitHub Pages build (scripts/build_site.py) produces a site that can load the app."""

import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_site", REPO_ROOT / "scripts" / "build_site.py")
build_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_site)


def test_requirements_skip_streamlit_and_pytest():
    reqs = build_site.runtime_requirements()
    assert "streamlit" not in reqs and "pytest" not in reqs
    assert {"pandas", "numpy", "plotly", "pyyaml"} <= set(reqs)


def test_build_writes_every_file_the_app_needs(tmp_path):
    out = tmp_path / "site"
    build_site.main(["--base-path", "WaitWatch-NI", "--out", str(out)])

    manifest = json.loads((out / "files.json").read_text(encoding="utf-8"))
    assert manifest["entrypoint"] in manifest["files"]
    assert len(manifest["version"]) == 12
    assert "config/settings.yaml" in manifest["files"]
    for rel in manifest["files"]:
        assert (out / rel).is_file(), rel

    for page in ("index.html", "404.html"):
        html = (out / page).read_text(encoding="utf-8")
        assert 'const BASE = "/WaitWatch-NI/"' in html
        assert "__BASE_PATH__" not in html


def test_version_changes_when_a_source_file_changes(tmp_path, monkeypatch):
    """Each deploy gets a new version, so browsers can't reuse stale cached files."""
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "requirements.txt").write_text("pandas\n", encoding="utf-8")
    (repo / "site").mkdir()
    (repo / "site" / "index.html").write_text("__BASE_PATH__", encoding="utf-8")
    home = repo / "app" / "Home.py"
    monkeypatch.setattr(build_site, "REPO_ROOT", repo)

    def version():
        out = tmp_path / "out"
        build_site.main(["--out", str(out)])
        return json.loads((out / "files.json").read_text(encoding="utf-8"))["version"]

    home.write_text("print('old')\n", encoding="utf-8")
    first = version()
    assert version() == first
    home.write_text("print('new')\n", encoding="utf-8")
    assert version() != first
