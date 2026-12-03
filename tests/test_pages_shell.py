# SPDX-License-Identifier: FSL-1.1-ALv2
"""The two front pages of the published static site and their shared stylesheet.

pages/index.html (English, site root) and pages/zh-tw/index.html (Traditional
Chinese) exist only in the assembled site, never in the Python package. They
carry no script, load only pages/site.css, and hold the single external address
of the site.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PAGE_FILES = {"en": REPO / "pages" / "index.html",
              "zh": REPO / "pages" / "zh-tw" / "index.html"}
CSS = REPO / "pages" / "site.css"
PLAYGROUND = REPO / "src" / "apl_sidecar" / "app" / "local_playground" / "index.html"
REPO_URL = "https://github.com/OIA-LAB/apl-sidecar"
LANGUAGES = ("en", "zh")
ENTRY_PREFIX = {"en": "app/local_playground/?scenario=",
                "zh": "../app/local_playground/?scenario="}
LANG_PARAM = {"en": "en", "zh": "zh"}
SWITCH_LABEL = "繁體中文"
CJK = re.compile(r"[⺀-⿿　-〿㐀-鿿豈-﫿＀-￯]")

by_language = pytest.mark.parametrize("language", LANGUAGES)


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _source(language: str) -> str:
    return PAGE_FILES[language].read_text(encoding="utf-8")


def _tags(language: str) -> list[tuple[str, dict[str, str | None]]]:
    parser = _Tags()
    parser.feed(_source(language))
    return parser.tags


def _hrefs(language: str) -> list[str]:
    return [attrs["href"] for tag, attrs in _tags(language) if tag == "a"]


def _entries(language: str) -> list[str]:
    return [a["href"] for tag, a in _tags(language)
            if tag == "a" and a.get("class") == "entry"]


def _playground_links(language: str) -> list[str]:
    return [h for h in _hrefs(language) if h.startswith(ENTRY_PREFIX[language])]


def _scenario_ids(language: str) -> list[str]:
    ids = []
    for href in _entries(language):
        query = href.split("?", 1)[1]
        ids.append(dict(part.split("=") for part in query.split("&"))["scenario"])
    return ids


def _css() -> str:
    return CSS.read_text(encoding="utf-8")


def test_both_front_pages_and_the_stylesheet_exist():
    for path in (*PAGE_FILES.values(), CSS):
        assert path.is_file(), path


@by_language
def test_the_only_external_address_is_the_repository(language):
    source = _source(language)
    # the top-bar GitHub button and the source line both point at the repository
    assert source.count("https://") == source.count(REPO_URL) == 2
    assert source.count("http://") == 0
    assert _hrefs(language).count(REPO_URL) == 2


@by_language
def test_it_loads_only_the_shared_stylesheet_and_runs_nothing(language):
    source = _source(language).lower()
    for forbidden in ("<script", "<img", "<iframe", "<style", "@import", "url("):
        assert forbidden not in source, forbidden
    links = [a for tag, a in _tags(language) if tag == "link"]
    sheets = [a["href"] for a in links if a.get("rel") == "stylesheet"]
    assert sheets == ["site.css" if language == "en" else "../site.css"]
    assert all(a.get("rel") in {"stylesheet", "alternate"} for a in links)


def test_no_front_page_file_references_another_origin():
    for language in LANGUAGES:
        source = _source(language)
        assert "@import" not in source and "url(" not in source
        # the repository link is the only absolute address in either page
        assert source.replace(REPO_URL, "").count("//") == 0, language
        assert source.count("http://") == 0
    css = _css()
    for forbidden in ("http://", "https://", "//", "@import", "url("):
        assert forbidden not in css, forbidden


@by_language
def test_one_entry_link_per_playground_scenario(language):
    scenarios = re.findall(r'class="choice" data-ex="([^"]+)"',
                           PLAYGROUND.read_text(encoding="utf-8"))
    assert len(scenarios) == 3
    assert _entries(language) == [
        f"{ENTRY_PREFIX[language]}{scenario}&lang={LANG_PARAM[language]}&from=site"
        for scenario in scenarios]


def test_both_pages_list_the_same_three_scenarios_in_the_same_order():
    assert _scenario_ids("en") == _scenario_ids("zh")
    assert len(_scenario_ids("en")) == 3


@by_language
def test_every_link_and_resource_path_is_relative_or_the_repository(language):
    for tag, attrs in _tags(language):
        for name in ("href", "src"):
            value = attrs.get(name)
            if value is None:
                continue
            assert not value.startswith("/"), f"<{tag} {name}={value!r}>"
            assert value == REPO_URL or "://" not in value, value


@by_language
def test_install_command_is_plain_text_and_names_only_published_commands(language):
    source = _source(language)
    block = re.search(r'<pre id="install-cmd">(.*?)</pre>', source, re.DOTALL)
    assert block and block.group(1).split() == [
        "pip", "install", "apl-sidecar", "apl", "demo"]
    assert "apl playground" not in source
    assert source.count("<h1>") == 1


def test_each_page_declares_its_own_language_and_points_at_the_other():
    en, zh = _source("en"), _source("zh")
    assert '<html lang="en">' in en
    assert '<html lang="zh-Hant">' in zh
    assert '<html lang="zh-Hant">' not in en and '<html lang="en">' not in zh
    assert 'hreflang="en" href="./"' in en and 'hreflang="zh-Hant" href="zh-tw/"' in en
    assert 'hreflang="en" href="../"' in zh and 'hreflang="zh-Hant" href="./"' in zh


def test_english_page_is_english_and_switches_to_the_chinese_page():
    source = _source("en")
    assert source.count(SWITCH_LABEL) == 1
    assert not CJK.search(source.replace(SWITCH_LABEL, "")), \
        "no CJK character outside the single language-switch label"
    switch = [a for tag, a in _tags("en") if tag == "a" and a.get("hreflang")]
    assert [(a["href"], a["hreflang"]) for a in switch] == [("zh-tw/", "zh-Hant")]
    assert all("lang=en&from=site" in h for h in _entries("en"))


def test_chinese_page_enters_the_playground_in_chinese_and_switches_back():
    entries = _entries("zh")
    assert len(entries) == 3
    assert all(h.endswith("&lang=zh&from=site") for h in entries)
    assert all(h.startswith("../app/local_playground/?scenario=") for h in entries)
    switch = [a for tag, a in _tags("zh") if tag == "a" and a.get("hreflang")]
    assert [(a["href"], a["hreflang"]) for a in switch] == [("../", "en")]
    assert CJK.search(_source("zh"))


@by_language
def test_claim_discipline_is_stated(language):
    source = re.sub(r"\s+", " ", _source(language))
    if language == "en":
        assert "it does not claim zero leakage, provider non-retention, or anonymity" in source
        assert "fictional" in source and "manually curated" in source
    else:
        assert "不宣稱零洩漏、不宣稱供應商不留存、不宣稱匿名" in source
        assert "虛構" in source and "人工策展" in source


def test_touch_targets_and_narrow_layout_are_declared_in_the_shared_stylesheet():
    css = _css()
    entry = re.search(r"a\.entry\s*{([^}]*)}", css).group(1)
    assert "padding:24px" in entry and "min-height:176px" in entry
    for selector in ("a.repo", ".btn.small"):
        rule = re.search(rf"{re.escape(selector)}\s*{{([^}}]*)}}", css)
        assert rule and "min-height:44px" in rule.group(1), selector
    assert "min-height:44px" in re.search(r"\.langswitch a, \.langswitch b\s*{([^}]*)}",
                                          css).group(1)
    assert "min-height:48px" in re.search(r"\.btn\s*{([^}]*)}", css).group(1)
    assert "@media (max-width:860px)" in css and "@media (max-width:560px)" in css
    for language in LANGUAGES:
        assert 'name="viewport" content="width=device-width, initial-scale=1"' \
            in _source(language)


def test_the_front_pages_are_inside_the_public_claims_scan():
    from tests import test_public_claims

    scanned = set(test_public_claims.public_files())
    for path in PAGE_FILES.values():
        assert path in scanned, path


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


def _scope(language: str) -> _Scope:
    parser = _Scope()
    parser.feed(_source(language))
    return parser


@by_language
def test_anchors_scenarios_container_and_repo_link_are_unique(language):
    scope = _scope(language)
    assert [i for i, _ in scope.ids].count("scenarios") == 1
    assert scope.ids.count(("repo-link", "a")) == 1
    assert [i for i, _ in scope.ids].count("repo-link") == 1
    assert scope.scenario_hrefs == _entries(language)
    assert len(scope.scenario_hrefs) == 3
    repo = [a for tag, a in _tags(language) if tag == "a" and a.get("id") == "repo-link"]
    assert [a["href"] for a in repo] == [REPO_URL]
    entry_links = [a for tag, a in _tags(language)
                   if tag == "a" and a.get("class") == "entry"]
    assert len(entry_links) == 3


@by_language
def test_markup_is_static_only_no_handlers_and_no_form_controls(language):
    for tag, attrs in _tags(language):
        assert tag not in {"form", "input", "button", "textarea", "select"}, tag
        for name in attrs:
            assert not name.lower().startswith("on"), f"<{tag} {name}>"


@by_language
def test_wording_does_not_claim_offline_or_zero_network(language):
    scope = _scope(language)
    values = [v for _, attrs in _tags(language) for v in attrs.values() if v]
    visible = " ".join(scope.text + values).lower()
    for phrase in ("offline", "off-line", "離線", "零網路", "no network", "zero network"):
        assert phrase not in visible, phrase


@by_language
def test_it_names_intent_isolation_and_says_the_replies_are_mock(language):
    source = re.sub(r"\s+", " ", _source(language))
    if language == "en":
        assert "intent isolation" in source
        assert "pre-written sample text (mock)" in source
        assert "does not guarantee that intent cannot be reconstructed" in source
    else:
        assert "意圖隔離" in source
        assert "預先寫好的示範文字（mock）" in source
        assert "不保證意圖無法被重建" in source
