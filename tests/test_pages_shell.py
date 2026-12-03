# SPDX-License-Identifier: FSL-1.1-ALv2
"""pages/index.html: the front page of the published static site.

It exists only in the assembled site (never in the Python package), carries no
script and loads nothing, and holds the single external address of the site.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SHELL = REPO / "pages" / "index.html"
PLAYGROUND = REPO / "src" / "apl_sidecar" / "app" / "local_playground" / "index.html"
REPO_URL = "https://github.com/OIA-LAB/apl-sidecar"


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _source() -> str:
    return SHELL.read_text(encoding="utf-8")


def _tags() -> list[tuple[str, dict[str, str | None]]]:
    parser = _Tags()
    parser.feed(_source())
    return parser.tags


def _hrefs() -> list[str]:
    return [attrs["href"] for tag, attrs in _tags() if tag == "a"]


def test_the_only_external_address_is_the_repository():
    source = _source()
    assert source.count("https://") == 1
    assert source.count(REPO_URL) == 1
    assert source.count("http://") == 0
    assert _hrefs().count(REPO_URL) == 1


def test_it_loads_nothing_and_runs_nothing():
    source = _source().lower()
    for forbidden in ("<script", "<img", "<link", "<iframe", "@import", "url("):
        assert forbidden not in source, forbidden
    assert source.count("<style>") == 1


def test_one_entry_link_per_playground_scenario():
    scenarios = re.findall(r'class="choice" data-ex="([^"]+)"',
                           PLAYGROUND.read_text(encoding="utf-8"))
    assert len(scenarios) == 3
    entries = [h for h in _hrefs() if h.startswith("app/local_playground/?scenario=")]
    assert entries == [
        f"app/local_playground/?scenario={scenario}&lang=zh&from=site"
        for scenario in scenarios]


def test_every_link_and_resource_path_is_relative_or_the_repository():
    for tag, attrs in _tags():
        for name in ("href", "src"):
            value = attrs.get(name)
            if value is None:
                continue
            assert not value.startswith("/"), f"<{tag} {name}={value!r}>"
            assert value == REPO_URL or "://" not in value, value


def test_install_command_and_both_languages_are_present():
    source = _source()
    block = re.search(r'<pre id="install-cmd">(.*?)</pre>', source, re.DOTALL)
    assert block and block.group(1).split() == [
        "pip", "install", "apl-sidecar", "apl", "demo"]
    assert "apl playground" not in source
    assert '<html lang="zh-Hant">' in source
    assert source.count('lang="en"') >= 5
    assert "<h1>" in source and source.count("<h1>") == 1


def test_claim_discipline_is_stated_in_both_languages():
    source = re.sub(r"\s+", " ", _source())
    assert "it does not claim zero leakage, provider non-retention, or anonymity" in source
    assert "不宣稱零洩漏、不宣稱供應商不留存、不宣稱匿名" in source
    assert "fictional" in source and "虛構" in source
    assert "manually curated" in source and "人工策展" in source


def test_touch_targets_and_narrow_layout_are_declared_in_the_inline_style():
    style = re.search(r"<style>(.*?)</style>", _source(), re.DOTALL).group(1)
    for selector in ("a.entry", "a.repo"):
        rule = re.search(rf"{re.escape(selector)}\s*{{([^}}]*)}}", style)
        assert rule and "min-height:44px" in rule.group(1), selector
    assert "min-width:44px" in re.search(r"a\.repo\s*{([^}]*)}", style).group(1)
    assert 'name="viewport" content="width=device-width, initial-scale=1"' in _source()
    assert "text-transform" not in style


def test_the_shell_is_inside_the_public_claims_scan():
    from tests import test_public_claims

    assert SHELL in set(test_public_claims.public_files())


class _Scope(HTMLParser):
    """Collects <a href> inside id=scenarios, plus every element id, tag and text."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: list[tuple[str, str]] = []
        self.scenario_hrefs: list[str] = []
        self.text: list[str] = []
        self._stack: list[bool] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        inside = (bool(self._stack) and self._stack[-1]) or attrs.get("id") == "scenarios"
        if attrs.get("id") is not None:
            self.ids.append((attrs["id"], tag))
        if tag == "a" and inside:
            self.scenario_hrefs.append(attrs["href"])
        self._stack.append(inside)

    def handle_endtag(self, tag):
        if self._stack:
            self._stack.pop()

    def handle_data(self, data):
        self.text.append(data)


def _scope() -> _Scope:
    parser = _Scope()
    parser.feed(_source())
    return parser


def test_anchors_scenarios_container_and_repo_link_are_unique():
    scope = _scope()
    assert [i for i, _ in scope.ids].count("scenarios") == 1
    assert scope.ids.count(("repo-link", "a")) == 1
    assert [i for i, _ in scope.ids].count("repo-link") == 1
    assert scope.scenario_hrefs == [
        h for h in _hrefs() if h.startswith("app/local_playground/?scenario=")]
    assert len(scope.scenario_hrefs) == 3
    repo = [a for tag, a in _tags() if tag == "a" and a.get("id") == "repo-link"]
    assert [a["href"] for a in repo] == [REPO_URL]


def test_markup_is_static_only_no_handlers_and_no_form_controls():
    for tag, attrs in _tags():
        assert tag not in {"form", "input", "button", "textarea", "select"}, tag
        for name in attrs:
            assert not name.lower().startswith("on"), f"<{tag} {name}>"


def test_wording_does_not_claim_offline_or_zero_network():
    scope = _scope()
    values = [v for _, attrs in _tags() for v in attrs.values() if v]
    visible = " ".join(scope.text + values).lower()
    for phrase in ("offline", "off-line", "離線", "零網路", "no network", "zero network"):
        assert phrase not in visible, phrase


def test_it_names_intent_isolation_and_says_the_replies_are_mock():
    source = re.sub(r"\s+", " ", _source())
    assert "意圖隔離" in source and "intent isolation" in source
    assert "預先寫好的示範文字（mock）" in source
    assert "pre-written sample text (mock)" in source
    assert "不保證意圖無法被重建" in source
    assert "does not guarantee that intent cannot be reconstructed" in source
