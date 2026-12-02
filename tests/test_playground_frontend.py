# SPDX-License-Identifier: FSL-1.1-ALv2
"""Static checks on the playground front end.

This repository has no JavaScript test runner. Behaviour is exercised in a
real browser by scripts/browser_acceptance.js; the tests here pin the
source-level facts that script and the design rely on.
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
APP = REPO / "src" / "apl_sidecar" / "app" / "local_playground"


def _js() -> str:
    return (APP / "app.js").read_text(encoding="utf-8")


def _css() -> str:
    return (APP / "style.css").read_text(encoding="utf-8")


def _function(source: str, name: str) -> str:
    """Source text of one top-level function (through its closing brace)."""
    match = re.search(rf"^(?:async )?function {re.escape(name)}\(.*?^}}$",
                      source, re.MULTILINE | re.DOTALL)
    assert match, f"function {name} not found in app.js"
    return match.group(0)


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text)


# ---------------------------------------------------------------- verify

def test_capability_probe_is_the_generatekey_call_from_the_design():
    probe = _squash(_function(_js(), "ed25519Supported"))
    assert 'crypto.subtle.generateKey( { name: "Ed25519" }, false, ["sign", "verify"])' \
        in probe
    assert "!crypto.subtle" in probe          # missing subtle -> unsupported
    assert "catch (e) { return false; }" in probe


def test_verify_order_is_capability_key_hash_signature():
    body = _function(_js(), "verifyReceipt")
    order = [body.index("ed25519Supported()"),
             body.index('ftext("spec/"'),
             body.index("crypto.subtle.importKey("),
             body.index("recomputed !== receipt.receipt_hash"),
             body.index("crypto.subtle.verify(")]
    assert order == sorted(order), "verification steps are out of order"


def test_verify_never_reports_a_bare_boolean():
    body = _function(_js(), "verifyReceipt")
    assert set(re.findall(r'state: "([a-z-]+)"', body)) == {
        "unsupported", "key-error", "fail", "ok"}
    assert "ok: false" not in body and "ok: true" not in body


def test_unsupported_is_a_third_verdict_state_with_its_own_style():
    show = _function(_js(), "showVerdict")
    for cls in ('"verdict-card ok"', '"verdict-card fail"',
                '"verdict-card unsupported"'):
        assert cls in show, cls
    css = _css()
    rules = {name: re.search(rf"\.verdict-card\.{name}\s*{{([^}}]*)}}", css)
             for name in ("ok", "fail", "unsupported")}
    assert all(rules.values()), "one verdict state has no CSS rule"
    styles = {name: _squash(match.group(1)) for name, match in rules.items()}
    assert len(set(styles.values())) == 3, "verdict states must look different"


def test_key_load_failure_hides_the_card_and_raises_the_banner():
    show = _squash(_function(_js(), "showVerdict"))
    branch = show[show.index('res.state === "key-error"'):
                  show.index('res.state === "unsupported"')]
    assert "card.hidden = true;" in branch
    assert "showErrorBanner(" in branch
    assert "verdict-card ok" not in branch and "verdict-card fail" not in branch


def test_a_newer_click_owns_the_verdict_card():
    show = _function(_js(), "showVerdict")
    assert "const seq = ++VERIFY_SEQ;" in show
    assert "if (seq !== VERIFY_SEQ) return;" in show


def test_unsupported_copy_exists_in_both_languages():
    js = _js()
    assert js.count("verdictUnsupported:") == 2
    assert js.count("verdictUnsupportedSub:") == 2
    assert "此瀏覽器不支援" in js
    assert js.count("apl verify") >= 2


def test_probe_failure_and_signature_result_are_pinned():
    body = _squash(_function(_js(), "verifyReceipt"))
    gate = _squash('if (!(await ed25519Supported())) return { state: "unsupported" };')
    assert gate in body, \
        "a failed capability probe must return the unsupported state"
    result = _squash('return ok ? { state: "ok" } : '
                     '{ state: "fail", reason: "Ed25519 signature invalid" };')
    assert result in body, \
        "the verify result must decide ok versus fail"
    ok_returns = re.findall(r'return[^;]*state: "ok"[^;]*;', body)
    assert len(ok_returns) == 1, \
        "the ok state may only be returned from the signature-result ternary"
