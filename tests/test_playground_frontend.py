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


# ---------------------------------------------------------------- layout

SCENARIO_IDS = ["00_private_matter", "01_private_code_context",
                "03_supplier_switch"]
FIXTURES = ["input.original.example.txt", "local_only.json",
            "provider_a_payload.txt", "provider_b_payload.txt",
            "receipt.json", "tampered_receipt.example.json", "view.json",
            "mock_answer_a.txt", "mock_answer_b.txt",
            "final_rehydrated_answer.txt"]
RISK_WORDS = ("LOW", "MEDIUM", "HIGH", "N/A", "低風險", "中風險", "高風險")


def _html() -> str:
    return (APP / "index.html").read_text(encoding="utf-8")


def _zh_block() -> str:
    js = _js()
    return js[js.index("\n  zh: {"):js.index("const T = I18N[LANG];")]


def test_three_scenarios_are_offered_in_order():
    assert re.findall(r'class="choice" data-ex="([^"]+)"', _html()) == SCENARIO_IDS


def test_every_element_the_script_and_the_acceptance_run_rely_on_exists():
    html = _html()
    for element_id in (
            "scenario-picker", "langswitch", "stage", "col-local", "col-outbound",
            "original", "tab-a", "tab-b", "page-a", "page-b", "recv-a", "recv-b",
            "step-1-btn", "step-2-btn", "step-3-btn", "step-1-panel",
            "step-2-panel", "step-3-panel", "signals", "leak-result",
            "rehydrated", "assessment-body", "verify-good", "verify-bad",
            "verdict-card", "install-cmd", "back-to-site-row"):
        assert html.count(f'id="{element_id}"') == 1, element_id
    for selector in set(re.findall(r'\$\("#([A-Za-z0-9-]+)"\)', _js())):
        if selector != "apl-error-banner":      # created by the script itself
            assert f'id="{selector}"' in html, f"app.js uses #{selector}"


def test_step_panels_start_hidden_and_later_steps_start_locked():
    html = _html()
    for number in (1, 2, 3):
        assert f'<div class="panel" id="step-{number}-panel" hidden>' in html
    assert 'id="step-1-btn">' in html
    assert 'id="step-2-btn" disabled>' in html
    assert 'id="step-3-btn" disabled>' in html
    assert '<main id="stage" hidden>' in html
    assert 'id="verdict-card" class="verdict-card" hidden>' in html


def test_set_step_drives_panels_buttons_and_the_body_marker():
    body = _squash(_function(_js(), "setStep"))
    assert "document.body.dataset.step = String(n);" in body
    assert '$("#step-" + i + "-panel").hidden = n < i;' in body
    assert '$("#step-" + i + "-btn").disabled = n < i - 1;' in body
    assert "document.body.dataset.scenario = EX;" in _function(_js(), "render")


def test_fixture_list_seen_by_the_asset_tests_is_the_full_set():
    """tests/test_playground_assets.py and the wheel smoke derive the files to
    probe from this exact source pattern; a fetch written any other way would
    silently drop out of those checks."""
    assert re.findall(r'dir \+ "([^"]+)"', _js()) == FIXTURES


def test_scenario_param_is_whitelisted_against_the_buttons():
    js = _js()
    body = _squash(_function(js, "initialScenario"))
    assert 'PARAMS.get("scenario")' in body
    assert "SCENARIOS.includes(requested) ? requested : DEFAULT_SCENARIO" in body
    assert 'const DEFAULT_SCENARIO = "00_private_matter";' in js


def test_a_slow_scenario_response_cannot_overwrite_a_newer_choice():
    body = _function(_js(), "loadExample")
    assert "const seq = ++LOAD_SEQ;" in body
    assert body.count("if (seq !== LOAD_SEQ) return;") == 2
    failure = body[body.index("catch (err)"):body.index("EX = ex;")]
    assert '$("#stage").hidden = true;' in failure
    assert "showErrorBanner(" in failure


def test_language_link_keeps_scenario_and_from_and_is_query_only():
    js = _js()
    body = _squash(_function(js, "langHref"))
    assert 'q.set("lang", lang);' in body
    assert 'q.set("scenario", EX || initialScenario());' in body
    assert 'if (FROM_SITE) q.set("from", "site");' in body
    assert 'return "?" + q.toString();' in body
    for absolute in ("location.pathname", "location.href", "location.origin"):
        assert absolute not in js, absolute


def test_back_link_exists_only_for_visitors_from_the_site():
    js, html = _js(), _html()
    assert 'href="../../"' not in html, "the back link must not be static"
    assert 'const FROM_SITE = PARAMS.get("from") === "site";' in js
    assert 'const BASE = "../../";' in js
    body = _squash(_function(js, "renderBackLink"))
    assert body.index("if (!FROM_SITE) return;") \
        < body.index('a.setAttribute("href", BACK_HREF[LANG]);')


def test_back_link_goes_to_the_front_page_in_the_visitors_language():
    js = _squash(_js())
    assert 'const BACK_HREF = { en: BASE, zh: BASE + "zh-tw/" };' in js
    assert 'setAttribute("href", BASE)' not in js
    # the language switch is a plain link that reloads the page, so LANG (and
    # with it the back link) is recomputed from the new query string
    assert 'const LANG = PARAMS.get("lang") === "zh" ? "zh" : "en";' in js
    assert 'a.setAttribute("href", langHref(lang));' in js


def test_no_root_absolute_paths_in_markup_or_script():
    for value in re.findall(r'(?:href|src)="([^"]*)"', _html()):
        assert not value.startswith("/"), value
    js = _js()
    assert 'setAttribute("href", "/' not in js
    assert 'fetch("/' not in js


def test_install_entry_is_plain_text_and_names_only_published_commands():
    html = _html()
    block = re.search(r'<pre class="cmd" id="install-cmd">(.*?)</pre>', html, re.DOTALL)
    assert block and block.group(1).split() == [
        "pip", "install", "apl-sidecar", "apl", "demo"]
    section = html[html.index('id="install"'):html.index("<footer")]
    assert "<a " not in section
    assert "apl playground" not in html
    assert "apl playground" not in _zh_block()


def test_pages_safe_copy_replaces_the_network_wording():
    text = (_html() + _js()).lower()
    for phrase in ("offline", "zero network", "no network", "零網路", "離線"):
        assert phrase not in text, phrase
    html = _squash(_html())
    assert "runs in your browser" in html
    assert "it contacts no model provider and no third-party origin" in html
    assert "不連線任何模型供應商或第三方網域" in _zh_block()


def test_claim_discipline_strings_in_both_languages():
    html = _squash(_html())
    zh = _zh_block()
    assert "user-guided masking and curated provider payloads" in html
    assert "it does not claim zero leakage" in html
    assert "人工引導遮罩與策展 payload" in zh
    assert "不宣稱零洩漏" in zh
    assert "範例本文為英文證物" not in _js()
    assert "The masking plan for this scenario is manually curated." in html
    assert "本情境的遮罩方案為人工策展" in zh


def test_every_translatable_element_has_a_chinese_string():
    zh = _zh_block()
    keys = set(re.findall(r'data-i18n(?:-html)?="([A-Za-z0-9]+)"', _html()))
    assert len(keys) > 30
    missing = sorted(k for k in keys
                     if not re.search(rf"^\s+{k}: ", zh, re.MULTILINE))
    assert not missing, missing


def test_every_scenario_has_story_copy_in_both_languages():
    js = _js()
    for scenario in SCENARIO_IDS:
        assert js.count(f'"{scenario}": {{') == 2, scenario


def test_unassessed_scenarios_never_borrow_a_risk_level():
    js = _js()
    body = _function(js, "renderAssessment")
    assert 'a.status === "assessed"' in body
    assert "T.notAssessed" in body and "T.notAssessedSub" in body
    assert 'notAssessed: "Not assessed",' in js
    assert 'notAssessed: "未評估",' in js
    assert "類別層級意圖仍可見" in js
    for line in js.splitlines():
        if "notAssessed" in line and ":" in line:
            assert not any(word in line for word in RISK_WORDS), line


def test_highlight_uses_the_term_file_then_the_latin_fallback():
    js = _js()
    assert "VIEW.highlight_terms || sensitiveTokens(localOnly)" in js
    body = _function(js, "highlight")
    assert "matchAll" in body and "esc(m[0])" in body


def test_css_keeps_text_case_and_meets_the_touch_target_floor():
    css = _css()
    assert "text-transform" not in css, "innerText would stop matching the copy"
    assert re.search(r"button\s*{[^}]*min-height:44px;[^}]*min-width:44px;", css)
    assert "@media (max-width:760px)" in css
    assert "[hidden] { display:none !important; }" in css


def test_cache_busting_version_is_shared():
    versions = re.findall(r"(?:style\.css|app\.js)\?v=(\d+)", _html())
    assert len(versions) == 2 and len(set(versions)) == 1


def _load_failure_branch(js: str) -> str:
    body = _function(js, "loadExample")
    start = body.index("} catch (err) {")
    end = body.index("\n  }\n", start) + len("\n  }")  # the branch's closing brace
    return body[start:end]


def test_stale_step_three_is_dropped_by_a_stage_generation_counter():
    js = _js()
    run = _function(js, "runStep3")
    assert "LOAD_SEQ" not in run, "a pending load must not become step 3's guard"
    assert "const gen = STAGE_GEN;" in run
    assert re.search(r"if \(gen !== STAGE_GEN\) return;", run)
    # the guard sits after the fetch and before any write to the page
    assert run.index("await Promise.all") < run.index("gen !== STAGE_GEN") \
        < run.index('$("#answer-a")') < run.index("setStep(3)")
    # the counter moves when a scenario settles and when a failed load hides it
    assert "STAGE_GEN += 1;" in _function(js, "render")
    assert "STAGE_GEN += 1;" in _load_failure_branch(js)
    # loadExample keeps its two LOAD_SEQ guards
    assert _function(js, "loadExample").count("seq !== LOAD_SEQ") == 2


def test_a_settled_scenario_removes_the_error_banner():
    render = _function(_js(), "render")
    assert 'const banner = $("#apl-error-banner");' in render
    assert "if (banner) banner.remove();" in render
    assert render.index("dataset.scenario = EX") < render.index("banner.remove()")


def test_failed_load_resets_steps_selection_and_language_link():
    failure = _load_failure_branch(_js())
    assert failure.startswith("} catch (err) {\n    if (seq !== LOAD_SEQ) return;")
    assert failure.endswith("return;\n  }")
    assert "DATA = data;" not in failure and "render()" not in failure
    assert "delete document.body.dataset.scenario;" in failure
    assert '$("#stage").hidden = true;' in failure
    assert "setStep(0);" in failure
    assert "EX = ex;" in failure
    assert 'b.classList.toggle("sel", b.dataset.ex === ex)' in failure
    assert "renderLangSwitch();" in failure
    assert "showErrorBanner(" in failure
    # nothing of the previous scenario stays reachable behind the hidden stage
    assert "DATA = VIEW = RECEIPT = TAMPERED = null;" in failure
    assert "VERIFY_SEQ += 1;" in failure


def test_failure_branch_deletes_the_scenario_marker():
    assert "delete document.body.dataset.scenario;" in _load_failure_branch(_js())


def test_external_ai_views_are_text_not_html():
    js = _js()
    assert '$("#recv-a").textContent = payloadA;' in js
    assert '$("#recv-b").textContent = payloadB;' in js
    assert not re.search(r'#recv-[ab]"\)\.innerHTML', js)


def test_vault_and_signals_lists_are_escaped():
    js = _js()
    vault = re.search(r'\$\("#vault"\)\.innerHTML = .*?;\n', js, re.S).group(0)
    assert "esc(" in vault
    signals = re.search(r'\$\("#signals"\)\.innerHTML = .*?;\n', js, re.S).group(0)
    assert "${esc(s)}" in signals


# ----------------------------------------------------------- first screen

BRIEF_FIELDS = ("ask", "briefA", "briefB", "keepKey", "keepLabel", "outcome")
EXAMPLES = REPO / "src" / "apl_sidecar" / "examples"


def _story_entry(lang: str, scenario: str) -> str:
    """Source text of STORY[lang][scenario]'s object literal."""
    js = _js()
    story = js[js.index("const STORY = {"):js.index("/* --------------------------- URL parameters")]
    lang_start = story.index(f"\n  {lang}: {{")
    other = "zh" if lang == "en" else "en"
    lang_end = story.index(f"\n  {other}: {{", lang_start) if lang == "en" else len(story)
    block = story[lang_start:lang_end]
    start = block.index(f'"{scenario}": {{')
    return block[start:block.index("\n    },", start)]


def test_every_story_has_the_six_brief_fields_in_both_languages():
    for lang in ("en", "zh"):
        for scenario in SCENARIO_IDS:
            entry = _story_entry(lang, scenario)
            for field in BRIEF_FIELDS:
                match = re.search(rf'^\s+{field}: "([^"]+)",$', entry, re.MULTILINE)
                assert match, f"{lang}/{scenario} lacks {field}"


def test_every_keep_key_is_a_local_only_key_of_its_scenario():
    import json
    for scenario in SCENARIO_IDS:
        keys = json.loads((EXAMPLES / scenario / "local_only.json")
                          .read_text(encoding="utf-8"))
        for lang in ("en", "zh"):
            entry = _story_entry(lang, scenario)
            key = re.search(r'keepKey: "([^"]+)"', entry).group(1)
            assert key in keys, f"{lang}/{scenario}: {key}"


def test_brief_block_sits_in_the_stage_before_the_comparison():
    html = _html()
    assert html.index('<main id="stage" hidden>') < html.index('id="brief"') \
        < html.index('id="compare"')
    for element_id in ("brief-ask", "brief-a", "brief-b", "brief-keep-label",
                       "brief-keep-value", "brief-outcome"):
        assert html.count(f'id="{element_id}"') == 1, element_id


def test_brief_is_filled_as_plain_text_from_the_fixture():
    js = _js()
    for element_id in ("brief-ask", "brief-a", "brief-b", "brief-keep-label",
                       "brief-outcome"):
        assert re.search(rf'\$\("#{element_id}"\)\.textContent = ', js), element_id
    assert '$("#brief-keep-value")' in js
    assert "keepValue.textContent = " in js
    assert not re.search(r'brief[-a-z]*"\)\.innerHTML', js)
    assert "keepValue.innerHTML" not in js
    assert "localOnly[story.keepKey]" in js
    assert "keepValue.hidden = kept === null;" in js


def test_the_new_chinese_keys_exist_for_every_new_translatable_element():
    zh = _zh_block()
    for key in ("briefA", "briefB", "briefLocal", "briefOutcome", "briefOutcomeMore",
                "tagFiction", "tagPrewritten", "tagLiveVerify", "charNote"):
        assert f'data-i18n="{key}"' in _html(), key
        assert re.search(rf"^\s+{key}: ", zh, re.MULTILINE), key


def test_percentages_are_labelled_as_characters():
    js = _js()
    assert "`${name} receives ${p} of the characters`" in js
    assert "`${name} 收到原文 ${p} 的字元`" in js
    assert "Percentages count characters. They do not measure how sensitive the content is." \
        in _html()
    assert "百分比按字元數計算，不代表內容的機密程度。" in js


def test_headline_is_intent_isolation_and_the_old_wording_is_gone():
    html, js = _html(), _js()
    assert "Intent isolation: each AI gets only a fragment." in html
    assert "意圖隔離：每家 AI 只拿到片段。" in js
    for word in ("Private Mode", "private browser window", "無痕"):
        for name, text in (("index.html", html), ("app.js", js), ("style.css", _css())):
            assert word not in text, f"{word} in {name}"


def test_footer_states_the_intent_limit_in_both_languages():
    assert "Intent isolation reduces what any single provider receives; a fragment " \
        "can still reveal intent, and APL does not guarantee that intent cannot be " \
        "reconstructed." in _squash(_html())
    assert "意圖隔離減少單一供應商拿到的內容；片段仍可能透露意圖，" \
        "APL 不保證意圖無法被重建。" in _js()


def test_install_block_contains_no_address():
    html = _html()
    section = html[html.index('<section class="act" id="install">'):]
    section = section[:section.index("</section>")]
    assert 'id="install-cmd"' in section
    for needle in ("http", "www.", "pypi.org", "github.com", "://", ".io/", ".com"):
        assert needle not in section, needle
    js = _js()
    for key in ("installTitle", "installNote"):
        for m in re.finditer(rf"{key}: \"([^\"]*)\"", js):
            assert not re.search(r"http|www\.|pypi|github|\.com", m.group(1)), key

