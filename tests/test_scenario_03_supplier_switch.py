# SPDX-License-Identifier: FSL-1.1-ALv2
"""Scenario 03 (Traditional Chinese fixture): file set, fictional-name list,
receipt key, and CLI behaviour on non-UTF-8 output streams."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "src" / "apl_sidecar" / "examples"
SCENARIO = EXAMPLES / "03_supplier_switch"
REFERENCE = EXAMPLES / "00_private_matter"
FICTIONAL_NAMES = ("子虛精密", "烏有材料", "鏡花粉體", "水月化工", "海市新材",
                   "賈亦真", "換羽")
NAMES_HEADING = "虛構名稱清單"


def _names(directory: Path) -> set[str]:
    return {p.name for p in directory.iterdir()
            if p.is_file() and p.name not in ("receipt.local.json",
                                              "receipt.live.json")}


def test_file_set_is_the_reference_set_plus_highlight_terms():
    assert _names(SCENARIO) == _names(REFERENCE) | {"highlight_terms.json"}


def test_readme_carries_a_non_empty_fictional_name_list():
    readme = (SCENARIO / "README.md").read_text(encoding="utf-8")
    heading = re.search(rf"^## .*{NAMES_HEADING}.*$", readme, re.MULTILINE)
    assert heading, f"README must have a '## ... {NAMES_HEADING}' section"
    section = readme[heading.end():].split("\n---\n", 1)[0]
    assert section.strip(), "the fictional-name section is empty"
    for name in FICTIONAL_NAMES:
        assert name in section, f"{name} is not listed under {NAMES_HEADING}"


def test_every_listed_name_is_used_and_marked_in_the_fixture():
    original = (SCENARIO / "input.original.example.txt").read_text(encoding="utf-8")
    terms = json.loads((SCENARIO / "highlight_terms.json").read_text(encoding="utf-8"))
    for name in FICTIONAL_NAMES:
        assert name in original, f"{name} listed as fictional but unused"
        assert name in terms, f"{name} is a name but not a highlight term"


def test_fixture_declares_itself_fictional_up_front():
    first_line = (SCENARIO / "input.original.example.txt").read_text(
        encoding="utf-8").splitlines()[0]
    assert "虛構範例" in first_line


def test_receipt_is_signed_with_the_scenario_key():
    receipt = json.loads((SCENARIO / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["signing_key_id"] == "apl-oss-demo-key-03"
    assert receipt["task_type"] == "supplier_switch"
    assert receipt["provenance"]["example_id"] == "03_supplier_switch"
    public_key = REPO / "src" / "apl_sidecar" / "spec" / "apl-oss-demo-key-03.pem"
    assert "BEGIN PUBLIC KEY" in public_key.read_text(encoding="utf-8")
    # the receipt itself stays pure ASCII: field names are ASCII identifiers
    (SCENARIO / "receipt.json").read_text(encoding="ascii")


def test_no_text_file_uses_characters_outside_the_bmp_or_cr():
    """JavaScript counts UTF-16 units, Python counts code points; keeping the
    fixture inside the BMP keeps both character counts identical."""
    for name in sorted(_names(SCENARIO)):  # skips git-ignored local receipts
        path = SCENARIO / name
        text = path.read_bytes().decode("utf-8")
        assert "\r" not in text, path.name
        assert all(ord(ch) <= 0xFFFF for ch in text), path.name


@pytest.mark.parametrize("command", ["mask", "preview", "rehydrate"])
def test_cli_survives_an_output_stream_that_cannot_encode_cjk(command):
    """A piped stdout on Windows uses the ANSI code page (cp1252 on CI), which
    cannot encode this fixture. PYTHONIOENCODING=ascii reproduces that on every
    OS. The command must finish with exit 0 instead of UnicodeEncodeError."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "ascii"
    result = subprocess.run(
        [sys.executable, "-m", "apl_sidecar.cli.apl", command, str(SCENARIO)],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stderr = result.stderr.decode("ascii", errors="replace")
    assert result.returncode == 0, stderr
    assert "UnicodeEncodeError" not in stderr
    result.stdout.decode("ascii")  # output is ASCII-safe (escapes, not crashes)
