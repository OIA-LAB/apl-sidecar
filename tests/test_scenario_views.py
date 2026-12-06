# SPDX-License-Identifier: FSL-1.1-ALv2
"""Committed view.json files must equal what scripts/build_scenario_views.py
generates from each scenario's sources (no hand edits, no drift)."""
import json
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "src" / "apl_sidecar" / "examples"

sys.path.insert(0, str(REPO / "scripts"))
try:
    import build_scenario_views as views
finally:
    sys.path.pop(0)

SCENARIOS = [d.name for d in views.scenario_dirs()]


def test_scenarios_with_a_committed_receipt_are_covered():
    assert "00_private_matter" in SCENARIOS
    assert "01_private_code_context" in SCENARIOS
    # no committed receipt -> not a playground scenario -> no view.json
    assert "02_market_entry_three_way" not in SCENARIOS


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_committed_view_matches_generator(scenario):
    target = EXAMPLES / scenario / views.VIEW_NAME
    assert target.is_file(), f"missing {target}; run scripts/build_scenario_views.py"
    committed = target.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert committed == views.render(views.build_view(EXAMPLES / scenario)), \
        f"{scenario}/view.json is stale; run scripts/build_scenario_views.py"


def test_no_stale_views():
    assert views.stale_views() == []


def test_reference_scenario_carries_the_engine_assessment():
    view = json.loads((EXAMPLES / "00_private_matter" / "view.json").read_text(
        encoding="utf-8"))
    assert view["assessment"]["status"] == "assessed"
    assert view["assessment"]["residual_risk"] == "MEDIUM"
    assert "category-level intent is still visible" in \
        view["assessment"]["residual_risk_note"]
    assert view["local_only_fields"] == [
        "parties", "codename_mapping", "consideration", "posture", "red_flags"]
    assert set(view["payload_routing"]) == {"mock_provider_a", "mock_provider_b"}
    assert view["highlight_terms"] is None


@pytest.mark.parametrize("scenario", [s for s in SCENARIOS if s != "00_private_matter"])
def test_other_scenarios_are_not_assessed(scenario):
    view = json.loads((EXAMPLES / scenario / "view.json").read_text(encoding="utf-8"))
    assert view["assessment"] == {"status": "not_assessed"}
    text = json.dumps(view["assessment"])
    for level in ("LOW", "MEDIUM", "HIGH", "N/A"):
        assert level not in text


def test_view_has_exactly_the_documented_keys():
    for scenario in SCENARIOS:
        view = json.loads((EXAMPLES / scenario / "view.json").read_text(encoding="utf-8"))
        assert list(view) == [
            "scenario_id", "task_type", "local_only_fields",
            "preserved_task_signals", "payload_routing", "highlight_terms",
            "assessment"], scenario
        assert view["scenario_id"] == scenario


def test_check_mode_detects_a_hand_edit(tmp_path: Path):
    examples = tmp_path / "examples"
    shutil.copytree(EXAMPLES / "01_private_code_context",
                    examples / "01_private_code_context")
    assert views.stale_views(examples) == []
    target = examples / "01_private_code_context" / "view.json"
    edited = json.loads(target.read_text(encoding="utf-8"))
    edited["assessment"] = {"status": "assessed", "residual_risk": "LOW",
                            "residual_risk_note": "hand edit"}
    target.write_text(views.render(edited), encoding="utf-8", newline="\n")
    assert views.stale_views(examples) == [target]
    views.write_views(examples)
    assert views.stale_views(examples) == []


def test_highlight_terms_file_is_validated(tmp_path: Path):
    scenario = tmp_path / "01_private_code_context"
    shutil.copytree(EXAMPLES / "01_private_code_context", scenario)
    (scenario / "highlight_terms.json").write_text('["ok", ""]', encoding="utf-8")
    with pytest.raises(SystemExit):
        views.build_view(scenario)
    (scenario / "highlight_terms.json").write_text('["dup", "dup"]', encoding="utf-8")
    with pytest.raises(SystemExit):
        views.build_view(scenario)
    (scenario / "highlight_terms.json").write_text('["Nortia Systems"]', encoding="utf-8")
    assert views.build_view(scenario)["highlight_terms"] == ["Nortia Systems"]


GOOD_PLAN = (
    "task_type: private_matter\n"
    "local_only_fields:\n  - parties\n"
    "preserved_task_signals:\n  - task type\n"
    "payload_routing:\n  mock_provider_a: summary\n"
)


def _scenario_with_plan(tmp_path: Path, plan_text: str) -> Path:
    scenario = tmp_path / "01_private_code_context"
    shutil.copytree(EXAMPLES / "01_private_code_context", scenario)
    (scenario / "masking_plan.yaml").write_text(plan_text, encoding="utf-8", newline="\n")
    return scenario


def test_minimal_valid_plan_builds(tmp_path: Path):
    view = views.build_view(_scenario_with_plan(tmp_path, GOOD_PLAN))
    assert view["local_only_fields"] == ["parties"]


@pytest.mark.parametrize("plan_text, field", [
    ("task_type: private_matter\n"
     "preserved_task_signals:\n  - x\n"
     "payload_routing:\n  a: b\n", "local_only_fields"),
    ("task_type: private_matter\n"
     "local_only_fields: parties\n"
     "preserved_task_signals:\n  - x\n"
     "payload_routing:\n  a: b\n", "local_only_fields"),
    ("task_type: private_matter\n"
     "local_only_fields:\n  - 任務類型: 盡職調查\n"
     "preserved_task_signals:\n  - x\n"
     "payload_routing:\n  a: b\n", "local_only_fields"),
    ("task_type: private_matter\n"
     "local_only_fields:\n  - parties\n"
     "preserved_task_signals:\n  - yes\n"
     "payload_routing:\n  a: b\n", "preserved_task_signals"),
    ("task_type: private_matter\n"
     "local_only_fields:\n  - parties\n"
     "preserved_task_signals:\n  - x\n", "payload_routing"),
    ("task_type: private_matter\n"
     "local_only_fields:\n  - parties\n"
     "preserved_task_signals:\n  - x\n"
     "payload_routing:\n  a: 7\n", "payload_routing"),
    ("local_only_fields:\n  - parties\n"
     "preserved_task_signals:\n  - x\n"
     "payload_routing:\n  a: b\n", "task_type"),
    ("", "masking_plan.yaml"),
])
def test_malformed_masking_plan_is_rejected(tmp_path: Path, plan_text, field):
    scenario = _scenario_with_plan(tmp_path, plan_text)
    with pytest.raises(SystemExit, match=field):
        views.build_view(scenario)


def test_reference_scenario_without_an_assessment_is_an_error(monkeypatch):
    monkeypatch.setattr(views.demo, "build_assessment",
                        lambda paths, view: views.demo.NEUTRAL_ASSESSMENT)
    with pytest.raises(SystemExit, match="Residual disclosure risk"):
        views.build_view(EXAMPLES / views.demo.REFERENCE_SCENARIO_ID)
