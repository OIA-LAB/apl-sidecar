# Web Demo

The web demo is the playground front end
(`src/apl_sidecar/app/local_playground/`) delivered two ways from the same
files and the same fixtures:

| Delivery | Served by | Front page |
|---|---|---|
| Local | `apl playground`, a loopback server on your machine | none: the server root redirects to the playground |
| Static site | any static host, from the directory written by `scripts/build_pages_site.py` | two pages, one per language (below) |

## Front pages

The static site has one front page per language, each at its own address, and
both use the one stylesheet `pages/site.css`:

| Page | Source | Address in the site | `<html lang>` |
|---|---|---|---|
| English | `pages/index.html` | the site root | `en` |
| Traditional Chinese | `pages/zh-tw/index.html` | `zh-tw/` | `zh-Hant` |

Each page carries a language switch that links to the other page, and each
page's entry links open the playground in the page's own language
(`lang=en` from the English page, `lang=zh` from the Chinese page, both with
`from=site`). The pages are static: no script, no font or image, no resource
from another origin. The playground uses the same dark colour scheme as the
front pages.

It is a guided replay of bundled fictional scenarios. It calls no model, takes
no free-text input, and loads nothing from a third-party origin: the page
requests only its own files, the scenario fixtures, and the public
verification keys from the server that delivered it. Receipt verification runs
in the visitor's browser with WebCrypto.

The demo shows what left the local machine in each scenario. It does not claim
zero leakage, provider non-retention, or anonymity, and every masking plan in
it is manually curated.

## First screen

Above the two columns the playground shows a short brief for the loaded
scenario: one question ("does it need to know ...?"), what Provider A and
Provider B each receive, which local-only field stays on the machine, and what
the local result is. The sentences come from the `STORY` table in `app.js`
(English and Traditional Chinese); the kept value is the verbatim text of one
field of the scenario's `local_only.json`, shown as plain text and not
translated. The percentages in the page are shares of characters, not a measure
of how sensitive the content is.

## Scenarios

| Id | Fixture language | Reconstruction assessment |
|---|---|---|
| `00_private_matter` | English | the engine's fixed value for this reference scenario |
| `01_private_code_context` | English | not assessed |
| `03_supplier_switch` | Traditional Chinese | not assessed |

`02_market_entry_three_way` is not offered here: the playground shows two
provider payloads and that scenario has three. A scenario without an engine
assessment is labelled "Not assessed" and shows no risk level.

## URL parameters

| Parameter | Effect |
|---|---|
| `lang` | `zh` selects the Traditional Chinese interface; any other value is English |
| `scenario` | preselects a scenario id; an unknown value falls back to `00_private_matter` |
| `from` | `from=site` adds a link back to the site's front page in the install section: `../../` (the English page) when `lang` is not `zh`, `../../zh-tw/` (the Chinese page) when `lang=zh` |

The language switch keeps `scenario` and `from`, and the back link follows the
language that is showing: switching the playground from Chinese to English
turns `../../zh-tw/` into `../../`, and switching back reverses it.

**Deep links published outside the site (video end cards, posts, slides) must
always carry `from=site`, and Chinese material must point at the Chinese
pages.** Relative to the site root:

```text
zh-tw/                                                               Chinese front page
app/local_playground/?scenario=03_supplier_switch&lang=zh&from=site  Chinese playground
./                                                                   English front page
app/local_playground/?scenario=00_private_matter&lang=en&from=site   English playground
```

A Chinese deep link into the playground without `lang=zh` shows the English
interface, and its back link then leads to the English front page.

Without `from=site` the playground shows only the plain-text install command
and offers no route to the front page or the source repository. The parameter
is left out only by `apl playground`, where the server root redirects back to
the playground itself.

## Verification states

Both verify buttons run the same four steps and end in one of three cards:

1. capability probe (`crypto.subtle.generateKey` with Ed25519) — on failure the
   card says the browser does not support Ed25519 verification and points to
   `apl verify`; neither button shows a pass or a fail;
2. public key load — a key file that cannot be fetched raises the error banner
   and hides the card;
3. canonical hash comparison — a mismatch is a failed verification;
4. Ed25519 signature check — verified or failed.

A browser that passes the probe but cannot import the key or complete the
check is treated as unsupported.

## Changing or adding a scenario

- `view.json` is generated. Edit `masking_plan.yaml` or `highlight_terms.json`
  and run `python scripts/build_scenario_views.py`; a stale file fails
  `tests/test_scenario_views.py`.
- A scenario whose text is not written in Latin script must ship
  `highlight_terms.json` (a JSON array of exact terms to mark in the original
  task). No term and no `local_only.json` value may appear in a provider
  payload; `tests/test_scenario_leak_strict.py` enforces this with no length
  floor.
- Receipts are signed with `python scripts/sign_scenario_receipt.py`. Private
  keys live in the signer's own key directory and are never committed; only
  the public key goes into `src/apl_sidecar/spec/`.
- The playground offers a scenario when `index.html` has a `.choice` button
  for it and `app.js` has its entry in `STORY` for both languages. The front
  pages (`pages/index.html` and `pages/zh-tw/index.html`) each need a matching
  entry link.

## Build the static site locally

```bash
python scripts/build_pages_site.py --out /tmp/pagesroot/apl-sidecar
python -m http.server 8795 --bind 127.0.0.1 --directory /tmp/pagesroot
# open http://127.0.0.1:8795/apl-sidecar/
```

Serving the parent directory puts the site under a sub-path, which is how a
project site is hosted. No link or resource path in the output starts with
`/`; the only absolute URL is the repository link on the front pages. The
build script fails when a link in any page points at a file the site does not
contain, so the Chinese page's `../` paths are checked the same way.

## Acceptance run

`scripts/browser_acceptance.js` checks both deliveries in a real browser. Open
the demo, paste the file into the developer tools console, and read the
summary line `APL-ACCEPTANCE: … PASS / … FAIL / … SKIP`. The full report is in
`window.__aplAcceptanceResult.report`. Run it once against `apl playground`
and once against the locally built static site, in every browser being signed
off. Against the static site it covers both front pages and the switch
between them; against `apl playground` those rows are reported as SKIP.

## Publishing

`.github/workflows/pages.yml` assembles the site with the same build script
and deploys it to GitHub Pages. It has a single trigger, `workflow_dispatch`:
a maintainer starts it by hand. Pages must first be enabled for the repository
with GitHub Actions as its source. Neither step happens automatically.
