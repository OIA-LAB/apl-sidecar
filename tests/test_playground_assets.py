# SPDX-License-Identifier: FSL-1.1-ALv2
"""`apl playground` must serve every fixture and public key its front end loads.

The asset list is derived from the front end itself (app.js + index.html) by
scripts/smoke_installed_wheel.py::playground_asset_paths, the same function the
installed-wheel smoke uses, so the two delivery modes are checked against one
list. The editable-install path is covered here; installed-wheel mode is covered by
tests/test_packaged_resources.py::test_packaged_public_key_fallback.
"""
import os
import sys
from pathlib import Path

from apl_sidecar.cli.commands import _resources

REPO = Path(__file__).resolve().parents[1]
PACKAGE = REPO / "src" / "apl_sidecar"
APP = PACKAGE / "app" / "local_playground"
EXAMPLES = PACKAGE / "examples"

sys.path.insert(0, str(REPO / "scripts"))
try:
    import smoke_installed_wheel as smoke
finally:
    sys.path.pop(0)


def _asset_paths() -> list[str]:
    return smoke.playground_asset_paths(APP, EXAMPLES)


def _missing(root: Path) -> list[str]:
    return [path for path in _asset_paths()
            if not path.endswith("/") and not (root / path).is_file()]


def test_asset_list_is_derived_from_the_front_end():
    paths = _asset_paths()
    for expected in (
            "examples/00_private_matter/input.original.example.txt",
            "examples/00_private_matter/local_only.json",
            "examples/00_private_matter/provider_a_payload.txt",
            "examples/00_private_matter/provider_b_payload.txt",
            "examples/00_private_matter/receipt.json",
            "examples/00_private_matter/tampered_receipt.example.json",
            "examples/00_private_matter/mock_answer_a.txt",
            "examples/00_private_matter/mock_answer_b.txt",
            "examples/00_private_matter/final_rehydrated_answer.txt",
            "examples/01_private_code_context/receipt.json",
            "spec/apl-oss-demo-key-02.pem",
            "spec/apl-oss-demo-key.pem"):
        assert expected in paths, expected
    assert len(paths) == len(set(paths))


def test_playground_root_contains_every_front_end_asset():
    missing = _missing(_resources.playground_root())
    assert not missing, "not under playground_root():\n" + "\n".join(missing)


def test_playground_root_without_source_tree(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(_resources, "SOURCE_ROOT", tmp_path / "missing-source")
    missing = _missing(_resources.playground_root())
    assert not missing, "not under playground_root():\n" + "\n".join(missing)


def test_playground_root_is_one_directory_per_call():
    first = _resources.playground_root()
    second = _resources.playground_root()
    for root in (first, second):
        assert (root / "app" / "local_playground" / "index.html").is_file()
        assert (root / "examples").is_dir() and (root / "spec").is_dir()


def test_playground_serves_every_front_end_asset(tmp_path: Path):
    """HTTP level: start the real server on a free port from a neutral cwd and
    request every asset. probe_playground always stops the server and raises
    SystemExit naming each path that did not return 200."""
    smoke.probe_playground(
        [sys.executable, "-m", "apl_sidecar.cli.apl", "playground"],
        tmp_path, os.environ.copy(), _asset_paths())
