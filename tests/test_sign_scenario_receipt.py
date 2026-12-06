# SPDX-License-Identifier: FSL-1.1-ALv2
"""scripts/sign_scenario_receipt.py: the maintainer signing path, exercised
with a throwaway key in a temp key dir (never the real demo key)."""
import json
import shutil
import sys
from pathlib import Path

import pytest

from apl_verifier import VerifyError
from apl_sidecar.cli.commands import _verifier_boot

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "src" / "apl_sidecar" / "examples"

sys.path.insert(0, str(REPO / "scripts"))
try:
    import sign_scenario_receipt as signer
finally:
    sys.path.pop(0)

KEY_ID = "throwaway-test-key"


@pytest.fixture()
def workspace(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("APL_KEY_DIR", str(tmp_path / "keys"))
    scenario = tmp_path / "examples" / "01_private_code_context"
    shutil.copytree(EXAMPLES / "01_private_code_context", scenario)
    for stale in ("receipt.json", "tampered_receipt.example.json",
                  "inspect.expected.txt"):
        (scenario / stale).unlink()
    return {"scenario": scenario, "spec": tmp_path / "spec",
            "keys": tmp_path / "keys"}


def test_keygen_splits_private_and_public(workspace):
    public_path = signer.keygen(KEY_ID, workspace["spec"])
    assert public_path == workspace["spec"] / f"{KEY_ID}.pem"
    assert "PRIVATE" not in public_path.read_text(encoding="utf-8")
    assert "BEGIN PUBLIC KEY" in public_path.read_text(encoding="utf-8")
    private_path = workspace["keys"] / f"{KEY_ID}.private.pem"
    assert private_path.is_file()
    assert sorted(p.name for p in workspace["spec"].iterdir()) == [f"{KEY_ID}.pem"]


def test_keygen_refuses_to_overwrite(workspace):
    signer.keygen(KEY_ID, workspace["spec"])
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        signer.keygen(KEY_ID, workspace["spec"])


def test_key_dir_inside_the_repository_is_refused(monkeypatch):
    monkeypatch.setenv("APL_KEY_DIR", str(REPO / "keys"))
    with pytest.raises(SystemExit, match="inside the repository"):
        signer.private_key_path(KEY_ID)


def test_bad_key_id_is_refused(workspace):
    with pytest.raises(SystemExit, match="key id must match"):
        signer.keygen("../escape", workspace["spec"])


def test_sign_requires_an_existing_private_key(workspace):
    workspace["spec"].mkdir()
    (workspace["spec"] / f"{KEY_ID}.pem").write_text("not a key", encoding="utf-8")
    with pytest.raises(SystemExit, match="private key not found"):
        signer.sign(workspace["scenario"], KEY_ID, workspace["spec"])


def test_sign_writes_verifiable_fixtures(workspace):
    public_path = signer.keygen(KEY_ID, workspace["spec"])
    receipt = signer.sign(workspace["scenario"], KEY_ID, workspace["spec"])
    scenario = workspace["scenario"]

    written = json.loads((scenario / "receipt.json").read_text(encoding="utf-8"))
    assert written == receipt
    assert written["signing_key_id"] == KEY_ID
    assert written["task_type"] == "private_code_context"
    assert written["provenance"]["example_id"] == "01_private_code_context"
    _verifier_boot.verify_receipt(written, str(public_path))  # must not raise

    tampered = json.loads(
        (scenario / "tampered_receipt.example.json").read_text(encoding="utf-8"))
    changed = [k for k in written if written[k] != tampered[k]]
    assert changed == ["max_single_provider_exposure"]
    with pytest.raises(VerifyError):
        _verifier_boot.verify_receipt(tampered, str(public_path))

    expected = (scenario / "inspect.expected.txt").read_text(encoding="utf-8")
    assert "APL INSPECT -- examples\\01_private_code_context\\receipt.json" in expected
    assert f"signing_key_id:    {KEY_ID}" in expected
    assert str(scenario) not in expected  # no machine path in a committed file

    for token in ("LOW", "MEDIUM", "HIGH", "N/A"):
        assert token not in written["signature"]["value"]
    for path in scenario.iterdir():
        assert "PRIVATE" not in path.read_text(encoding="utf-8", errors="replace")


def test_sign_refuses_a_leaking_payload(workspace):
    signer.keygen(KEY_ID, workspace["spec"])
    payload = workspace["scenario"] / "provider_a_payload.txt"
    payload.write_text(payload.read_text(encoding="utf-8") + "\nhearthgrid-core\n",
                       encoding="utf-8")
    with pytest.raises(SystemExit, match="leak check failed"):
        signer.sign(workspace["scenario"], KEY_ID, workspace["spec"])
    assert not (workspace["scenario"] / "receipt.json").exists()
