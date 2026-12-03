# SPDX-License-Identifier: FSL-1.1-ALv2
"""Maintainer tool: sign a scenario's committed receipt with a repo demo key.

The PRIVATE key lives only in the user key dir (~/.apl-sidecar/keys, or
$APL_KEY_DIR) and is never written inside the repository. The matching PUBLIC
key is written to src/apl_sidecar/spec/<key-id>.pem so a fresh clone, an
installed wheel, and the browser playground can all verify the receipt.

    python scripts/sign_scenario_receipt.py keygen --key-id <key-id>
    python scripts/sign_scenario_receipt.py sign <scenario_dir> --key-id <key-id>

`sign` writes three files into the scenario directory: receipt.json,
tampered_receipt.example.json (one number changed; must fail verification)
and inspect.expected.txt. Re-run it whenever a payload, mock answer,
local_only.json or masking_plan.yaml of that scenario changes.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import re
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from apl_sidecar.cli.commands import _common as c
from apl_sidecar.cli.commands import _resources, _signing, _verifier_boot, run_mock
from apl_sidecar.cli.commands import inspect as inspect_cmd

REPO = Path(__file__).resolve().parents[1]
SPEC_DIR = REPO / "src" / "apl_sidecar" / "spec"
_KEY_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
# The playground shows the receipt JSON on a page whose acceptance check
# forbids these tokens for scenarios without an engine assessment. A base64
# signature can contain them by chance, so signing retries until it does not.
_FORBIDDEN_IN_SIGNATURE = ("LOW", "MEDIUM", "HIGH", "N/A")
TAMPERED_EXPOSURE = 0.999999


def _check_key_id(key_id: str) -> None:
    if not _KEY_ID.match(key_id):
        raise SystemExit("key id must match [A-Za-z0-9._-]{1,64}")


def private_key_path(key_id: str) -> Path:
    """Where the private key lives: the user key dir, never the repository."""
    _check_key_id(key_id)
    key_dir = _resources.user_key_dir().resolve()
    if key_dir == REPO or REPO in key_dir.parents:
        raise SystemExit(f"refusing a key dir inside the repository: {key_dir}")
    return key_dir / f"{key_id}.private.pem"


def keygen(key_id: str, spec_dir: Path = SPEC_DIR) -> Path:
    """Create a new Ed25519 keypair. Refuses to overwrite either half."""
    private_path = private_key_path(key_id)
    public_path = spec_dir / f"{key_id}.pem"
    for existing in (private_path, public_path):
        if existing.exists():
            raise SystemExit(f"refusing to overwrite existing key file: {existing}")
    key = Ed25519PrivateKey.generate()
    private_path.parent.mkdir(parents=True, exist_ok=True)
    private_path.write_bytes(key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()))
    spec_dir.mkdir(parents=True, exist_ok=True)
    public_path.write_bytes(key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo))
    return public_path


def _load_private_key(key_id: str) -> Ed25519PrivateKey:
    path = private_key_path(key_id)
    if not path.is_file():
        raise SystemExit(
            f"private key not found: {path}\n"
            "Key creation and custody are a maintainer decision; see "
            "`sign_scenario_receipt.py keygen --help`.")
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise SystemExit(f"{path} is not an Ed25519 private key")
    return key


def _write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8", newline="\n")


def sign(scenario_dir: Path, key_id: str, spec_dir: Path = SPEC_DIR) -> dict:
    """Build, sign, self-verify and write the scenario's receipt fixtures."""
    scenario_dir = Path(scenario_dir)
    public_path = spec_dir / f"{key_id}.pem"
    if not public_path.is_file():
        raise SystemExit(f"public key not found: {public_path}")
    key = _load_private_key(key_id)
    paths = c.example_paths(scenario_dir)
    if set(paths["payloads"]) != set(c.PROVIDERS):
        raise SystemExit("only two-seat scenarios (mock_provider_a/b) can carry "
                         "a committed playground receipt")
    leaks = c.leak_findings(paths)
    if leaks:
        raise SystemExit("leak check failed; not signing:\n" + "\n".join(leaks))
    responses = {provider: c.read_text(paths["answers"][provider])
                 for provider in c.PROVIDERS}
    for _ in range(50):
        receipt = _signing.sign_receipt(
            run_mock.build_receipt_body(paths, responses), key, key_id)
        if not any(token in receipt["signature"]["value"]
                   for token in _FORBIDDEN_IN_SIGNATURE):
            break
    else:
        raise SystemExit("could not produce a signature free of reserved tokens")
    _verifier_boot.verify_receipt(receipt, str(public_path))  # raises on mismatch

    tampered = copy.deepcopy(receipt)
    tampered["max_single_provider_exposure"] = TAMPERED_EXPOSURE
    try:
        _verifier_boot.verify_receipt(tampered, str(public_path))
    except _verifier_boot.apl_verifier.VerifyError:
        pass
    else:
        raise SystemExit("tampered copy unexpectedly verified")

    receipt_path = scenario_dir / "receipt.json"
    _write_json(receipt_path, receipt)
    _write_json(scenario_dir / "tampered_receipt.example.json", tampered)

    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        if inspect_cmd.run(str(receipt_path)) != 0:
            raise SystemExit("apl inspect failed on the new receipt")
    shown = f"examples\\{scenario_dir.name}\\receipt.json"
    expected = captured.getvalue().replace(str(receipt_path), shown)
    (scenario_dir / "inspect.expected.txt").write_text(
        expected, encoding="utf-8", newline="\n")
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    keygen_parser = commands.add_parser(
        "keygen", help="create a new demo keypair (maintainer decision)")
    keygen_parser.add_argument("--key-id", required=True)
    sign_parser = commands.add_parser(
        "sign", help="write receipt.json, the tampered copy and inspect.expected.txt")
    sign_parser.add_argument("scenario_dir", type=Path)
    sign_parser.add_argument("--key-id", required=True)
    args = parser.parse_args(argv)
    if args.command == "keygen":
        public_path = keygen(args.key_id)
        print(f"public key written:  {public_path.relative_to(REPO).as_posix()}")
        print(f"private key written: {private_key_path(args.key_id)}")
        print("The private key must never be copied into the repository.")
        return 0
    receipt = sign(args.scenario_dir, args.key_id)
    print(f"signed {args.scenario_dir.name} with {args.key_id}")
    print(f"receipt_hash: {receipt['receipt_hash']}")
    for exposure in receipt["single_provider_exposure"]:
        print(f"  {exposure['provider_id']}: {exposure['exposure_ratio']:.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
