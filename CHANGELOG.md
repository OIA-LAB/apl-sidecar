# Changelog

## 0.3.3

Project links: the PyPI page now lists the homepage, repository, issues,
changelog and documentation, and the README gains a Contact / Feedback
section. The README tagline now says APL splits sensitive tasks across
providers "along lines you define". The `apl demo` exposure page is headed
"INTENT ISOLATION FOR AI — EXPERIMENTAL", and new receipts record the
installed package version in `provenance.apl_sidecar_version` instead of the
hard-coded "0.1.0-draft". `receipt_schema_version`, `policy_version` and the
bundled signed example receipts are unchanged.

apl-verifier unchanged; 0.3.0 remains current.

## 0.3.2

Playground first screen: a new block at the top of the stage answers, for each
scenario, which local-only field stays on the machine and what each provider
receives. The headline now leads with intent isolation instead of "Private Mode
for AI", and the exposure percentages are labelled as shares of characters, not
as a measure of how sensitive the content is. The footer states that a fragment
can still reveal intent.

apl-verifier unchanged; 0.3.0 remains current.

## 0.3.1

Playground fix: `apl playground` now serves the example fixtures and the public
verification keys next to the front end. Before this, an installed package (and
a src-layout checkout) served only `app/local_playground/`, so every fixture
request answered 404 and the page showed its error banner. A new test probes
every asset the front end loads, in both source and installed-wheel mode, and
`build` is now a dev dependency so the wheel test runs in CI instead of skipping.

Web demo: the playground is rearranged into two columns and three steps that
unlock in order, gains a third scenario (`03_supplier_switch`, fixture text in
Traditional Chinese, signed with the new public key `apl-oss-demo-key-03`), and
reads a generated `view.json` per scenario. Receipt verification now has a third
outcome for browsers without Ed25519 support, shown for both buttons. New URL
parameters `scenario` and `from`; the language switch keeps them. Page copy no
longer says the page makes no network requests: it requests its own files and
the fixtures from the server that delivered it and nothing else.

Static site: `scripts/build_pages_site.py` assembles the playground, the
fixtures, the public keys and two new front pages, English (`pages/index.html`)
and Traditional Chinese (`pages/zh-tw/index.html`), into a
directory any static host can serve from a sub-path. The front pages and the
playground share one dark colour scheme, and the playground's link back to the
site returns to the front page in the interface language. A manual-only workflow
(`.github/workflows/pages.yml`) deploys it; nothing is published automatically.
See `docs/web-demo.md`.

CLI: commands no longer stop with `UnicodeEncodeError` when a scenario contains
text the output stream cannot encode; such characters are written as escapes.

apl-verifier unchanged; 0.3.0 remains current.

## 0.3.0

Release alignment: `apl-verifier` is bumped to 0.3.0 (matching apl-sidecar's
minor bump) because it now rejects duplicate-member receipts it previously
accepted -- a behavior-breaking change on the same footing as the sidecar's.
The apl-sidecar dependency pin is now `apl-verifier>=0.3.0,<0.4.0`.

Deploy fix: the bundled `apl-verifier` exports `load_receipt_json` (used by the
duplicate-member/strict-parse path), so a clean `pip install apl-sidecar` no
longer resolves an older PyPI `apl-verifier` that lacks the function.

Release-hygiene comments: the `verifier.apl_verify` deprecation shim now says
removal in v0.4 (not v0.3, this tree's own version); the `release.yml` header
comments track the actual `apl-verifier>=0.3.0,<0.4.0` pin and drop the stale
`v0.2.0` tag reference; and `break_receipt.py` notes that its intentional plain
`json.loads` (a demo/tamper producer, not a trust boundary) is not a template
for reading receipts -- use `apl_verifier.load_receipt_json` there. No behavior
or release-logic changes.

CI fix: the installed-wheel smoke's measurement-floor probe now imports the
packaged modules under their `apl_sidecar.` namespace (`apl_sidecar.examples`,
`apl_sidecar.spec`) after the src-layout move; the old bare `examples`/`spec`
names no longer exist in an installed wheel and raised `ModuleNotFoundError`,
false-blocking sidecar-publish. Probe-only change; no runtime code touched.

## 0.2.2

Packaging fix: the wheel/sdist now ship `spec/apl-oss-demo-key-02.pem` (and the
JSON schemas + spec README/LICENSE), so the flagship `00_private_matter` demo
receipt verifies from a clean `pip install` — previously the bundled key was
omitted and `apl verify` failed with "no public key found for
signing_key_id='apl-oss-demo-key-02'". The `spec` package-data allowlist was
replaced with a glob (`*.pem`, `*.json`, `*.md`, `LICENSE`).

Measurement-floor smoke: the installed-wheel smoke now verifies **every**
shipped example receipt from an empty neutral cwd + empty `APL_KEY_DIR` (no
`--pubkey`), and asserts `resources.files('spec')` resolves under
site-packages — catching the cwd-shadow false-green that hid the 0.2.1 bug. The
false-green `test_packaged_public_key_fallback` unit test was rewritten to build
and install the wheel and run that same check from a temp cwd. The release
publish gate (unchanged in shape) blocks on this smoke.

Claim narrowing (no new assets shipped): clarified that the CC-BY spec's
conformance vectors live in the source repo, not the wheel (the wheel bundles
runtime + schemas + demo keys); documented that `02_market_entry_three_way`
ships no static receipt (run-mock/run-live generates it).

Docs: replaced the stale "install from this repository" line with
`pip install apl-sidecar` / `pipx install apl-sidecar` as the primary path and
clarified that the scenario READMEs' `examples/`-relative verify steps are the
source-checkout path.

apl-verifier unchanged; 0.2.0 remains current.

## 0.2.1

Demo: replace the 00 fixture scenario with a legal privileged-matter example
(M&A due diligence); regenerate demo receipts and mock outputs. Rename
examples/00_private_idea -> examples/00_private_matter.

apl-verifier unchanged; 0.2.0 remains current.

## 0.2.0

Layered relicensing. The runtime moves to Fair Source (FSL-1.1-ALv2); the
verifier is split into its own permanently Apache-2.0 package (`apl-verifier`);
the specification is CC BY 4.0. v0.1.0 remains MIT — its rights are unchanged.
See [LICENSING.md](LICENSING.md) for the full layer table and FAQ.

PyPI metadata note: the runtime `license` field is published as
`LicenseRef-FSL-1.1-ALv2`. The license itself is unchanged (FSL-1.1-ALv2, full
text in [LICENSE](LICENSE)); the `LicenseRef-` prefix is a temporary encoding
because the current publishing toolchain's SPDX license list does not yet carry
the `FSL-1.1-ALv2` identifier. Tracked in
[RESTORE_CANONICAL_ID.md](RESTORE_CANONICAL_ID.md).

## 0.1.0

Initial release (MIT): local exposure control and signed receipts for sensitive
AI tasks.
