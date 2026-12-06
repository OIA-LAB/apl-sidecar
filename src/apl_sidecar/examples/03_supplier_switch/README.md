# Example 03 — Supplier Switch (Traditional Chinese fixture)

> All content in this example is **fictional and synthetic**. The companies,
> the person, the project codename, the dates, the volumes, and the prices are
> invented. See the list of fictional names at the end of this file.

The fixture text is written in Traditional Chinese on purpose: it is the
scenario shown to visitors who arrive from Chinese-language material. The
file layout, the masking plan format, and the receipt are the same as in
`00_private_matter` and `01_private_code_context`.

## Why the original task is sensitive

The natural prompt is: "Here is our supplier-replacement working file — help
me compare specifications and prices." That single paste carries the company
name, who the current supplier is, the cost-reduction target, the switch
timeline, annual volume and unit price, the internal shortlist, and the
walk-away price. Any one of them tells an outside party that a supplier is
about to be replaced, and on what terms.

## How APL splits it for this demo

- `local_only.json` — the seven fields above. Their values stay on the machine.
- `provider_a_payload.txt` — a materials-specification task: which properties
  to compare and which inspection documents to request.
- `provider_b_payload.txt` — a price-and-capacity comparison framework task.
- `final_rehydrated_answer.txt` — both mock answers mapped back onto the local
  context, **locally**.
- `highlight_terms.json` — the exact terms the playground marks in the
  original task. The playground's default highlighter splits on Latin word
  boundaries and does not mark Chinese text, so this scenario lists its terms.

What stays visible to each provider is the **category of the task**: someone
is researching specifications, prices, and capacity for this class of filler
material. This scenario has no reconstruction assessment; the playground
shows it as "Not assessed" and reports no risk level for it.

Run it from a source checkout:

```bash
apl preview   examples/03_supplier_switch
apl mask      examples/03_supplier_switch   # leak-check
apl run-mock  examples/03_supplier_switch
apl rehydrate examples/03_supplier_switch
```

## How the receipt is verified

```bash
apl inspect examples/03_supplier_switch/receipt.json
apl verify  examples/03_supplier_switch/receipt.json
# -> Signature verified. Receipt chain valid.

apl verify  examples/03_supplier_switch/tampered_receipt.example.json
# -> Verification failed: receipt was modified or signature is invalid.
```

The receipt is signed with the demo key `apl-oss-demo-key-03`; its public half
ships in `spec/apl-oss-demo-key-03.pem`.

## Stricter leak check for this scenario

`apl mask` skips local-only values shorter than four characters. Chinese
names are often two to four characters long, so `tests/test_scenario_leak_strict.py`
applies no length floor: every `local_only.json` value and every
`highlight_terms.json` term must be absent (case-insensitively) from every
provider payload. The check is still exact-substring only; paraphrased or
partial disclosure is not detected.

## 虛構名稱清單 (fictional names used in this fixture)

Every name below is invented for this fixture. The company names are built
from Chinese idioms that mean "non-existent" or "illusory" (子虛烏有、鏡花水月、
海市蜃樓) so that a reader can tell at a glance they are not real entities.

| Name in the fixture | Role in the story | Kind |
| --- | --- | --- |
| 子虛精密 | the company doing the task | fictional company |
| 烏有材料 | the current supplier | fictional company |
| 鏡花粉體 | shortlisted candidate | fictional company |
| 水月化工 | shortlisted candidate | fictional company |
| 海市新材 | candidate set aside | fictional company |
| 賈亦真 | project owner | fictional person |
| 換羽 | internal project codename | fictional codename |

All figures (7 years, 100%, 12.3%, 17%, 9 months, the contract date in the
year 2099, 1,234 tonnes, 56.78 and 47.13 per kilogram) are invented as well.

---

This example uses user-guided masking and curated provider payloads.
Verification, signing, and exposure accounting are real. Automatic semantic
decomposition is a roadmap item, not a claim.
