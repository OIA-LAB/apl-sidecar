# SPDX-License-Identifier: FSL-1.1-ALv2
"""The assembled static site (scripts/build_pages_site.py) and its workflow.

The site is built into a temporary directory and checked on disk and over
HTTP from a sub-path, the way a project site is served. Nothing is published.
"""
import filecmp
import functools
import http.server
import re
import shutil
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PACKAGE = REPO / "src" / "apl_sidecar"
APP = PACKAGE / "app" / "local_playground"
EXAMPLES = PACKAGE / "examples"
WORKFLOW = REPO / ".github" / "workflows" / "pages.yml"

sys.path.insert(0, str(REPO / "scripts"))
try:
    import build_pages_site as site
    import smoke_installed_wheel as smoke
finally:
    sys.path.pop(0)


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("pagesroot") / "apl-sidecar"
    assert site.main(["--out", str(out)]) == 0
    return out


def test_layout_is_two_front_pages_plus_the_three_package_trees(built: Path):
    assert sorted(p.name for p in built.iterdir()) == [
        "app", "examples", "index.html", "site.css", "spec", "zh-tw"]
    for name in ("index.html", "site.css", "zh-tw/index.html"):
        assert filecmp.cmp(built / name, REPO / "pages" / name, shallow=False), name
    assert [p.name for p in (built / "zh-tw").iterdir()] == ["index.html"]
    assert [p.name for p in (built / "app").iterdir()] == ["local_playground"]


def test_playground_files_are_byte_identical_to_the_package(built: Path):
    names = sorted(p.name for p in APP.iterdir() if p.is_file())
    assert "index.html" in names and "app.js" in names and "style.css" in names
    match, mismatch, errors = filecmp.cmpfiles(
        APP, built / "app" / "local_playground", names, shallow=False)
    assert (mismatch, errors) == ([], []), (mismatch, errors)
    assert sorted(match) == names


def test_every_front_end_asset_is_in_the_site(built: Path):
    paths = smoke.playground_asset_paths(APP, EXAMPLES)
    assert len(paths) > 30
    missing = [p for p in paths if not p.endswith("/") and not (built / p).is_file()]
    assert not missing, missing


def test_no_python_caches_local_receipts_or_private_keys(built: Path):
    files = [p for p in built.rglob("*") if p.is_file()]
    assert files
    for path in files:
        assert path.suffix not in (".py", ".pyc"), path
        assert path.name not in ("receipt.local.json", "receipt.live.json"), path
        assert "__pycache__" not in path.parts, path
    for key in built.rglob("*.pem"):
        assert "PRIVATE" not in key.read_text(encoding="utf-8"), key


def test_no_html_link_or_resource_path_starts_with_a_slash(built: Path):
    pages = sorted(built.rglob("*.html"))
    assert len(pages) >= 3
    assert (built / "zh-tw" / "index.html") in pages
    for page in pages:
        for tag, attribute, value in site.html_links(page):
            assert not value.startswith("/"), f"{page.name}: <{tag} {attribute}={value!r}>"
    assert site.check_site(built) == []


def test_check_site_reports_a_root_absolute_link(tmp_path: Path):
    (tmp_path / "app" / "local_playground").mkdir(parents=True)
    (tmp_path / "index.html").write_text('<a href="/elsewhere">x</a>', encoding="utf-8")
    (tmp_path / "app" / "local_playground" / "index.html").write_text(
        '<script src="/app.js"></script>', encoding="utf-8")
    problems = site.check_site(tmp_path)
    assert len([p for p in problems if "is not relative" in p]) == 2
    assert any("zh-tw/index.html is missing" in p for p in problems)
    assert any("site.css is missing" in p for p in problems)


def test_check_site_reports_dead_and_foreign_links_on_the_chinese_page(built: Path,
                                                                       tmp_path: Path):
    site_copy = tmp_path / "copy"
    shutil.copytree(built, site_copy)
    assert site.check_site(site_copy) == []
    page = site_copy / "zh-tw" / "index.html"
    page.write_text(page.read_text(encoding="utf-8").replace(
        'href="../site.css"', 'href="site.css"').replace(
        'href="../app/', 'href="https://example.com/app/'), encoding="utf-8")
    problems = site.check_site(site_copy)
    assert any('zh-tw/index.html' in p and "points at nothing" in p for p in problems)
    assert any("is another origin" in p for p in problems)


def test_build_refuses_a_non_empty_directory(tmp_path: Path, capsys):
    (tmp_path / "keep.txt").write_text("mine", encoding="utf-8")
    assert site.main(["--out", str(tmp_path)]) == 1
    assert "non-empty" in capsys.readouterr().err
    assert [p.name for p in tmp_path.iterdir()] == ["keep.txt"]


def test_build_refuses_to_write_over_the_source_tree():
    with pytest.raises(site.SiteError):
        site.build(PACKAGE / "app" / "_site")
    assert not (PACKAGE / "app" / "_site").exists()


def test_site_serves_from_a_sub_path(built: Path):
    """A project site lives under /<repository>/, not at the host root."""
    handler = functools.partial(_QuietHandler, directory=str(built.parent))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}/{built.name}/"
    paths = ["", "site.css", "zh-tw/", "app/local_playground/",
             *smoke.playground_asset_paths(APP, EXAMPLES)]
    failures = []
    try:
        for path in paths:
            try:
                with urllib.request.urlopen(base + path, timeout=10) as response:
                    status = response.status
            except urllib.error.HTTPError as exc:
                status = exc.code
            if status != 200:
                failures.append(f"{status}  GET {path}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)
    assert not failures, failures


# -------------------------------------------------------------- workflow

def _workflow() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def _block(text: str, key: str) -> list[str]:
    """Lines nested under one top-level YAML key, comments removed."""
    lines = text.splitlines()
    start = lines.index(f"{key}:")
    body = []
    for line in lines[start + 1:]:
        if line and not line.startswith((" ", "#")):
            break
        if line.strip() and not line.strip().startswith("#"):
            body.append(line.rstrip())
    return body


def test_workflow_trigger_is_manual_dispatch_only():
    assert _block(_workflow(), "on") == ["  workflow_dispatch:"]
    uncommented = "\n".join(line for line in _workflow().splitlines()
                            if not line.strip().startswith("#"))
    for trigger in ("push:", "pull_request", "schedule:", "workflow_run",
                    "workflow_call", "release:", "repository_dispatch"):
        assert trigger not in uncommented, trigger


def test_workflow_builds_with_the_shared_script_and_least_privilege():
    text = _workflow()
    assert _block(text, "permissions") == ["  contents: read"]
    assert "      - run: python scripts/build_pages_site.py --out _site" in text
    assert re.search(r"uses: actions/upload-pages-artifact@v\d+\n\s+with:\n\s+path: _site\n",
                     text)
    assert re.search(r"uses: actions/deploy-pages@v\d+", text)
    deploy = text[text.index("  deploy:"):]
    assert "pages: write" in deploy and "id-token: write" in deploy
    assert "pages: write" not in text[:text.index("  deploy:")]
    assert "secrets." not in text
