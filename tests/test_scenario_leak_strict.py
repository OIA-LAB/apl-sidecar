# SPDX-License-Identifier: FSL-1.1-ALv2
"""Stricter leak gate for every bundled scenario.

`apl mask` (cli/commands/_common.py::leak_findings_from_texts) skips local-only
values shorter than four characters. Short CJK names fall under that floor, so
this gate applies NO length floor and also covers highlight_terms.json: every
local_only.json value and every highlight term must be absent, case-
insensitively, from every provider payload file of its scenario.

Still exact-substring only: paraphrased or partial disclosure is not detected.
"""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "src" / "apl_sidecar" / "examples"
SCENARIOS = sorted(d.name for d in EXAMPLES.iterdir()
                   if (d / "local_only.json").is_file())
TERM_SCENARIOS = [s for s in SCENARIOS
                  if (EXAMPLES / s / "highlight_terms.json").is_file()]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _payloads(scenario: str) -> dict[str, str]:
    return {p.name: _text(p).lower()
            for p in sorted((EXAMPLES / scenario).glob("provider_*_payload.txt"))}


def _needles(scenario: str) -> list[tuple[str, str]]:
    directory = EXAMPLES / scenario
    local_only = json.loads(_text(directory / "local_only.json"))
    needles = [(f"local_only[{field}]",
                value if isinstance(value, str) else str(value))
               for field, value in local_only.items()]
    terms_path = directory / "highlight_terms.json"
    if terms_path.is_file():
        needles += [(f"highlight_terms[{i}]", term)
                    for i, term in enumerate(json.loads(_text(terms_path)))]
    return needles


def test_every_bundled_scenario_is_covered():
    assert {"00_private_matter", "01_private_code_context",
            "02_market_entry_three_way", "03_supplier_switch"} <= set(SCENARIOS)
    assert "03_supplier_switch" in TERM_SCENARIOS


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_no_local_value_or_highlight_term_in_any_payload(scenario):
    payloads = _payloads(scenario)
    assert len(payloads) >= 2, f"{scenario}: expected at least two payload files"
    findings = []
    for label, needle in _needles(scenario):
        needle = needle.strip().lower()
        assert needle, f"{scenario}: {label} is blank"
        for name, text in payloads.items():
            if needle in text:
                findings.append(f"{label} found in {name}")
    assert not findings, f"{scenario}:\n" + "\n".join(findings)


@pytest.mark.parametrize("scenario", TERM_SCENARIOS)
def test_highlight_terms_all_occur_in_the_original(scenario):
    directory = EXAMPLES / scenario
    terms_path = directory / "highlight_terms.json"
    original = _text(directory / "input.original.example.txt")
    missing = [t for t in json.loads(_text(terms_path)) if t not in original]
    assert not missing, f"{scenario}: terms never shown, remove them: {missing}"


def test_the_gate_has_no_length_floor(tmp_path: Path, monkeypatch):
    """A two-character CJK value in a payload must be caught (the engine's
    own gate would skip it)."""
    scenario = tmp_path / "zz_probe"
    scenario.mkdir()
    (scenario / "local_only.json").write_text(
        json.dumps({"codename": "換羽"}, ensure_ascii=False), encoding="utf-8")
    (scenario / "provider_a_payload.txt").write_text("專案換羽的規格", encoding="utf-8")
    (scenario / "provider_b_payload.txt").write_text("無關內容", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "EXAMPLES", tmp_path)
    with pytest.raises(AssertionError, match="local_only\\[codename\\] found in "
                                             "provider_a_payload.txt"):
        test_no_local_value_or_highlight_term_in_any_payload("zz_probe")
