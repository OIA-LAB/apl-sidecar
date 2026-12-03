# Web Demo

The web demo is the playground front end
(`src/apl_sidecar/app/local_playground/`) delivered two ways from the same
files and the same fixtures:

| Delivery | Served by | Front page |
|---|---|---|
| Local | `apl playground`, a loopback server on your machine | none: the server root redirects to the playground |
| Static site | any static host, from the directory written by `scripts/build_pages_site.py` | `pages/index.html` |

It is a guided replay of bundled fictional scenarios. It calls no model, takes
no free-text input, and loads nothing from a third-party origin: the page
requests only its own files, the scenario fixtures, and the public
verification keys from the server that delivered it. Receipt verification runs
in the visitor's browser with WebCrypto.

The demo shows what left the local machine in each scenario. It does not claim
zero leakage, provider non-retention, or anonymity, and every masking plan in
it is manually curated.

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
| `from` | `from=site` adds a link back to the site's front page (`../../`) in the install section |

The language switch keeps `scenario` and `from`.

**Deep links published outside the site (video end cards, posts, slides) must
always carry `from=site`.** Relative to the site root:

```text
app/local_playground/?scenario=03_supplier_switch&lang=zh&from=site
```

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
  page (`pages/index.html`) needs a matching entry link.

## Build the static site locally

```bash
python scripts/build_pages_site.py --out /tmp/pagesroot/apl-sidecar
python -m http.server 8795 --bind 127.0.0.1 --directory /tmp/pagesroot
# open http://127.0.0.1:8795/apl-sidecar/
```

Serving the parent directory puts the site under a sub-path, which is how a
project site is hosted. No link or resource path in the output starts with
`/`; the only absolute URL is the repository link on the front page.

## Acceptance run

`scripts/browser_acceptance.js` checks both deliveries in a real browser. Open
the demo, paste the file into the developer tools console, and read the
summary line `APL-ACCEPTANCE: … PASS / … FAIL / … SKIP`. The full report is in
`window.__aplAcceptanceResult.report`. Run it once against `apl playground`
and once against the locally built static site, in every browser being signed
off.

## Publishing

`.github/workflows/pages.yml` assembles the site with the same build script
and deploys it to GitHub Pages. It has a single trigger, `workflow_dispatch`:
a maintainer starts it by hand. Pages must first be enabled for the repository
with GitHub Actions as its source. Neither step happens automatically.
