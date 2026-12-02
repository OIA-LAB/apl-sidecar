# SPDX-License-Identifier: FSL-1.1-ALv2
"""Generate each playground scenario's view.json from its own source files.

The playground front end reads view.json instead of parsing YAML in the
browser. Sources, per scenario directory:

  masking_plan.yaml     local-only field names, preserved task signals,
                        payload routing
  highlight_terms.json  optional; exact terms to mark in the original task
  engine assessment     the fixed reconstruction assessment the engine emits
                        for its bundled reference scenario only

view.json is a GENERATED file. Edit the sources and re-run this script;
tests/test_scenario_views.py fails when a committed view.json is stale.

    python scripts/build_scenario_views.py           # write every view.json
    python scripts/build_scenario_views.py --check   # exit 1 if any is stale
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from apl_sidecar.cli.commands import _common as c
from apl_sidecar.cli.commands import demo

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "src" / "apl_sidecar" / "examples"
VIEW_NAME = "view.json"
TERMS_NAME = "highlight_terms.json"

_RESIDUAL_RISK = re.compile(
    r"^## Residual disclosure risk\n`([A-Z]+)` — (.+)$", re.MULTILINE)


def scenario_dirs(examples: Path = EXAMPLES) -> list[Path]:
    """Scenarios the playground can show: those with a committed receipt."""
    return sorted(d for d in examples.iterdir()
                  if d.is_dir() and (d / "receipt.json").is_file())


def load_highlight_terms(scenario_dir: Path) -> list[str] | None:
    path = scenario_dir / TERMS_NAME
    if not path.is_file():
        return None
    terms = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(terms, list) or not terms
            or not all(isinstance(t, str) and t.strip() for t in terms)):
        raise SystemExit(f"{path}: must be a non-empty JSON array of non-blank strings")
    if len(set(terms)) != len(terms):
        raise SystemExit(f"{path}: duplicate terms")
    return terms


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_plan(plan: object, path: Path) -> None:
    """Reject a masking plan whose shape the view cannot represent faithfully."""
    if not isinstance(plan, dict):
        raise SystemExit(f"{path}: masking plan must be a mapping")
    if not _is_text(plan.get("task_type")):
        raise SystemExit(f"{path}: task_type must be a non-empty string")
    for key in ("local_only_fields", "preserved_task_signals"):
        items = plan.get(key)
        if not isinstance(items, list) or not items or not all(map(_is_text, items)):
            raise SystemExit(f"{path}: {key} must be a non-empty list of non-blank strings")
    routing = plan.get("payload_routing")
    if (not isinstance(routing, dict) or not routing
            or not all(_is_text(k) and _is_text(v) for k, v in routing.items())):
        raise SystemExit(
            f"{path}: payload_routing must be a non-empty mapping of non-blank strings")


def build_view(scenario_dir: Path) -> dict:
    paths = c.example_paths(scenario_dir)
    plan = c.load_masking_plan(paths)
    validate_plan(plan, paths["masking_plan"])
    assessment_text = demo.build_assessment(paths, c.exposure_view(paths))
    match = _RESIDUAL_RISK.search(assessment_text)
    if match:
        assessment = {"status": "assessed",
                      "residual_risk": match.group(1),
                      "residual_risk_note": match.group(2).strip()}
    elif scenario_dir.name == demo.REFERENCE_SCENARIO_ID:
        raise SystemExit(
            f"{scenario_dir.name}: engine assessment has no "
            "'## Residual disclosure risk' section")
    else:
        assessment = {"status": "not_assessed"}
    return {
        "scenario_id": scenario_dir.name,
        "task_type": plan["task_type"],
        "local_only_fields": list(plan["local_only_fields"]),
        "preserved_task_signals": list(plan["preserved_task_signals"]),
        "payload_routing": dict(plan["payload_routing"]),
        "highlight_terms": load_highlight_terms(scenario_dir),
        "assessment": assessment,
    }


def render(view: dict) -> str:
    return json.dumps(view, indent=2, ensure_ascii=False) + "\n"


def stale_views(examples: Path = EXAMPLES) -> list[Path]:
    """view.json paths that are missing or differ from a fresh build."""
    stale = []
    for scenario_dir in scenario_dirs(examples):
        target = scenario_dir / VIEW_NAME
        expected = render(build_view(scenario_dir))
        actual = (target.read_text(encoding="utf-8").replace("\r\n", "\n")
                  if target.is_file() else None)
        if actual != expected:
            stale.append(target)
    return stale


def write_views(examples: Path = EXAMPLES) -> list[Path]:
    written = []
    for scenario_dir in scenario_dirs(examples):
        target = scenario_dir / VIEW_NAME
        target.write_text(render(build_view(scenario_dir)),
                          encoding="utf-8", newline="\n")
        written.append(target)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="do not write; exit 1 if any view.json is stale")
    args = parser.parse_args(argv)
    if args.check:
        stale = stale_views()
        for path in stale:
            print(f"stale: {path.relative_to(REPO).as_posix()}")
        if stale:
            print("run: python scripts/build_scenario_views.py")
            return 1
        print("all view.json files are current")
        return 0
    for path in write_views():
        print(f"wrote {path.relative_to(REPO).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
