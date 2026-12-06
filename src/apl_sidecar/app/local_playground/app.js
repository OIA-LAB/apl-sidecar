"use strict";
/* APL Sidecar playground — one static front end, two deliveries: the local
 * server started by `apl playground`, and a static site assembled from the
 * same files. It calls no model and no third-party origin; it only fetches
 * the example fixtures and public keys published next to it
 * (../../examples and ../../spec).
 * Layout: two columns (local task | what each provider receives), then three
 * steps unlocked in order, then the receipt proof.
 * Bilingual UI chrome: English by default, `?lang=zh` for Traditional
 * Chinese. Fixture text stays in each scenario's own language.
 * URL parameters: `lang`, `scenario` (preselects a scenario id), `from`
 * (`from=site` adds a link back to the site's front page).
 * Verification is REAL: canonical hash + Ed25519 via WebCrypto. */

const $ = s => document.querySelector(s);
const BASE = "../../";
const PARAMS = new URLSearchParams(location.search);
const LANG = PARAMS.get("lang") === "zh" ? "zh" : "en";
const FROM_SITE = PARAMS.get("from") === "site";
const SCENARIOS = [...document.querySelectorAll(".choice")].map(b => b.dataset.ex);
const DEFAULT_SCENARIO = "00_private_matter";
let EX = null, DATA = null, VIEW = null, RECEIPT = null, TAMPERED = null;
let STEP = 0, LOAD_SEQ = 0, VERIFY_SEQ = 0;
/* Bumped each time the stage content is settled (a scenario rendered, or a
 * failed load hid the stage); lets a request started earlier detect that. */
let STAGE_GEN = 0;

/* ------------------------------- i18n ------------------------------- */
const I18N = {
  en: {
    // dynamic strings only — English static text lives in the HTML
    verifying: "verifying in your browser...",
    verdictOk: "✓ Signature verified. Receipt chain valid.",
    verdictOkSub: "Recomputed the canonical hash and checked the Ed25519 " +
                  "signature with WebCrypto — locally, just now.",
    verdictFail: "✗ Verification failed: receipt was modified or signature is invalid.",
    verdictUnsupported: "This browser does not support Ed25519 verification.",
    verdictUnsupportedSub: "No pass or fail is shown here for either button. " +
      "Verify on your own machine instead: pip install apl-sidecar, then run " +
      "apl verify on the receipt file.",
    tamperNote: " — this copy differs from the real receipt by one number.",
    provider: key => `Provider ${key}`,
    sees: (name, p) => `${name} receives ${p} of the characters`,
    charsOf: (n, p) => `${n.toLocaleString()} characters — <b>${p}</b> of the original`,
    goodConsequence: (worst, n) =>
      `Worst single provider: ${worst} of the characters — and none of the ` +
      `${n} sensitive fields. No single provider saw the full task context.`,
    sumLocal: n => `${n} fields — only their SHA-256 fingerprints enter the receipt.`,
    chars: n => ` (${n.toLocaleString()} characters)`,
    fieldsOnly: n => `${n} (fingerprints only)`,
    leakOk: (values, terms) => terms
      ? `Leak check passed: none of the ${values} local-only values and none of ` +
        `the ${terms} marked terms appears verbatim in either payload.`
      : `Leak check passed: none of the ${values} local-only values appears ` +
        `verbatim in either payload.`,
    leakFound: n => `Leak check FAILED: ${n} verbatim match(es) found in the payloads.`,
    residualRisk: "Residual disclosure risk:",
    assessFixed: "A fixed value the engine carries for this one reference " +
      "scenario — not a calibrated probability, and not an analysis of your own tasks.",
    notAssessed: "Not assessed",
    notAssessedSub: "The engine carries a fixed assessment for one reference " +
      "scenario only. No risk level is shown for this scenario.",
    backToSite: "Install guide and source code",
  },
  zh: {
    kicker: "APL Sidecar · 遊樂場 · 在你的瀏覽器裡執行 · 免金鑰 · 不呼叫任何模型",
    hook: "意圖隔離：每家 AI 只拿到片段。",
    lead: "把整份任務貼進同一個 AI 對話框，<b>那家供應商就看到了 100%</b>。APL 把任務拆開交給不同的 AI——<b>沒有任何一家看得到全貌</b>——只留本機的欄位不送出，並簽發一張可以驗證的收據。",
    briefA: "供應商 A 收到",
    briefB: "供應商 B 收到",
    briefLocal: "留在你的電腦",
    briefOutcome: "本機結果",
    briefOutcomeMore: "完整內容在步驟 3。",
    tagFiction: "虛構案例",
    tagPrewritten: "AI 回覆為預先寫好（mock）",
    tagLiveVerify: "收據驗證在你的瀏覽器裡執行",
    charNote: "百分比按字元數計算，不代表內容的機密程度。",
    tryWith: "選個情境試：",
    ex00: "機密併購案",
    ex01: "私有 repo 與 bug",
    ex03: "替代供應商評估",
    colLocalTitle: "原始任務（本地）",
    colLocalSub: "平常的做法：這一整份貼進同一個對話框",
    withoutMeter: "單一供應商看到你任務的 <b>100%</b>",
    colOutTitle: "外部 AI 實際收到的內容",
    colOutSub: "同一個任務，經 APL 切分——每家供應商各一頁",
    tabA: "供應商 A",
    tabB: "供應商 B",
    stepsTitle: "三個步驟，依序進行",
    stepsSub: "每一步解鎖下一步。這一頁不會呼叫任何模型。",
    step1Btn: "分析揭露",
    step2Btn: "確認出站",
    step3Btn: "執行任務",
    curatedNote: "本情境的遮罩方案為人工策展。",
    localTitle: "只留在本機的欄位",
    tagNever: "永不出境",
    c2Details: "顯示 local-only 欄位原值",
    signalsTitle: "刻意保留的任務訊號",
    signalsSub: "這些訊號仍會讓供應商看到，回答才有用。",
    aSees: "供應商 A 看到",
    bSees: "供應商 B 看到",
    aDetails: "顯示 payload A",
    bDetails: "顯示 payload B",
    leakNote: "僅做完全相符的字串比對：改寫過或部分的揭露不在偵測範圍。",
    tagMock: "mock · 固定回覆",
    c4Line: "以固定的範例回覆代替真模型——不呼叫任何模型、不使用任何金鑰。",
    ansA: "Mock 回答 A",
    ansB: "Mock 回答 B",
    c5Title: "你的機器把真正的答案拼回來",
    tagRehydrate: "本機重組",
    c5Line: "泛用建議＋你的保險箱＝一份沒有任何供應商看過的完整方案。",
    assessTitle: "重建評估",
    act3Title: "憑什麼相信這些？",
    act3Sub: "因為每次執行都簽發收據：誰看了什麼、看了多少、留在本機的欄位指紋——" +
             "Ed25519 簽章。下面的驗證<b>就在你的瀏覽器裡現場計算</b>（WebCrypto）。" +
             "這是數學，不是動畫。",
    btnGood: "驗證收據",
    btnBad: "驗證「被竄改」的副本",
    hint: "被竄改的副本只差<b>一個數字</b>。這就夠了。",
    receiptDetails: "完整收據 JSON",
    installTitle: "在自己的電腦上執行",
    installNote: "需要 Python 3.11 以上。第二行指令會以 mock 供應商重播一個內建的虛構情境，" +
                 "並寫出一張你可以自己驗證的收據。",
    footer: "所有範例內容皆為虛構；範例本文維持各情境原本的語言，切換介面語言時不翻譯。" +
            "P0 採用人工引導遮罩與策展 payload——自動語意切分是 roadmap 項目，不是 P0 宣稱。" +
            "APL 呈現的是<b>什麼離開了本機</b>；不宣稱零洩漏、不宣稱供應商不留存、不宣稱匿名。" +
            "本頁只向提供本頁的同一個伺服器讀取頁面檔與範例檔；不連線任何模型供應商或第三方網域。" +
            "意圖隔離減少單一供應商拿到的內容；片段仍可能透露意圖，APL 不保證意圖無法被重建。",
    verifying: "正在你的瀏覽器裡驗證…",
    verdictOk: "✓ 簽章驗證通過。收據鏈有效。",
    verdictOkSub: "剛剛在本機用 WebCrypto 重算 canonical hash 並驗 Ed25519 簽章。",
    verdictFail: "✗ 驗證失敗：收據已被修改或簽章無效。",
    verdictUnsupported: "此瀏覽器不支援 Ed25519 驗證。",
    verdictUnsupportedSub: "兩顆按鈕在這裡都不顯示通過或失敗。請改在自己的電腦上驗證：" +
      "pip install apl-sidecar，再對收據檔執行 apl verify。",
    tamperNote: "——這份副本與真收據只差一個數字。",
    provider: key => `供應商 ${key}`,
    sees: (name, p) => `${name} 收到原文 ${p} 的字元`,
    charsOf: (n, p) => `${n.toLocaleString()} 字元——原文的 <b>${p}</b>`,
    goodConsequence: (worst, n) =>
      `最壞的單一供應商也只拿到 ${worst} 的字元——而且 ${n} 個機密欄位一個都沒拿到。` +
      `沒有任何一家看到完整任務。`,
    sumLocal: n => `${n} 個欄位——收據裡只有它們的 SHA-256 指紋。`,
    chars: n => `（${n.toLocaleString()} 字元）`,
    fieldsOnly: n => `${n}（僅指紋）`,
    leakOk: (values, terms) => terms
      ? `洩漏檢查通過：${values} 個 local-only 值與 ${terms} 個標記詞，` +
        `都沒有以原文出現在任何一份 payload。`
      : `洩漏檢查通過：${values} 個 local-only 值都沒有以原文出現在任何一份 payload。`,
    leakFound: n => `洩漏檢查未通過：在 payload 中找到 ${n} 處原文相符。`,
    residualRisk: "殘餘揭露風險：",
    assessFixed: "這是引擎為這一個參考情境內建的固定值（說明原文為英文；大意：具名的敏感細節" +
      "留在本機，但類別層級意圖仍可見於每一家供應商）。它不是校準過的機率，也不是對你自己任務的分析。",
    notAssessed: "未評估",
    notAssessedSub: "引擎只為一個參考情境內建固定評估；本情境不顯示任何風險等級。",
    backToSite: "安裝說明與原始碼",
  },
};
const T = I18N[LANG];

const STORY = {
  en: {
    "00_private_matter": {
      bad: "The provider now holds the parties' real identities, the deal " +
           "codename, the price terms, the board's posture, and the deal " +
           "red flags. In one paste.",
      sumOriginal: "Deal counsel's full working matter file for a confidential M&A matter.",
      sumA: "A codename-level request-list task — no real names, no terms, no posture.",
      sumB: "A codename-level cover-note task — no parties, no price, no red flags.",
      keepKey: "parties",
      ask: "You want AI help with M&A due diligence. Does it need to know who the buyer and the target are?",
      briefA: "Half of a due-diligence request list, by codename only",
      briefB: "The other half of the list, plus a cover-note draft",
      keepLabel: "The parties' real identities",
      outcome: "The two halves re-joined into one request list, and a cover note addressed to the real parties.",
    },
    "01_private_code_context": {
      bad: "The provider now holds your repo tree, a committed API key, a " +
           "customer name, and your competitive roadmap. In one paste.",
      sumOriginal: "Full repo working context: tree, code, an embedded key, " +
                   "customer and roadmap notes.",
      sumA: "A minimal bug repro — a 10-line snippet and one error, nothing else.",
      sumB: "A generic API-documentation task — no codebase, no internals.",
      keepKey: "secret_like_values",
      ask: "You want AI help fixing one bug. Does it need the rest of your private repo?",
      briefA: "A 10-line snippet and one error message",
      briefB: "A generic API-documentation task",
      keepLabel: "The API key committed in the repo",
      outcome: "The fix applied to the real file, the committed key flagged for rotation, and internal modules kept out of the public docs.",
    },
    "03_supplier_switch": {
      bad: "The provider now holds your company name, who your current " +
           "supplier is, the cost target, the switch timeline, volume and " +
           "unit price, the internal shortlist, and your walk-away price. " +
           "In one paste.",
      sumOriginal: "A full internal working file for replacing a supplier " +
                   "(fixture text is in Traditional Chinese).",
      sumA: "A materials-specification task — no company, no current supplier, no switch plan.",
      sumB: "A price-and-capacity framework task — no volume, no unit price, no timeline.",
      keepKey: "walk_away_price",
      ask: "You want AI help evaluating a replacement supplier. Does it need your walk-away price?",
      briefA: "A materials-specification task",
      briefB: "A price-and-capacity comparison framework",
      keepLabel: "Your walk-away price",
      outcome: "Samples and documents requested from the two shortlisted suppliers first, quotes after; the walk-away price is added back only here.",
    },
  },
  zh: {
    "00_private_matter": {
      bad: "那家供應商現在握有雙方真實身分、交易代號、價格條件、董事會的談判" +
           "姿態、還有交易的紅旗風險。一次貼上，全部奉上。",
      sumOriginal: "承辦律師一份機密併購案的完整工作卷宗。",
      sumA: "一個代號層級的清單整理任務——沒有真實名稱、沒有條件、沒有姿態。",
      sumB: "一個代號層級的函件草擬任務——沒有當事人、沒有價格、沒有紅旗。",
      keepKey: "parties",
      ask: "請 AI 幫忙整理併購案的盡職調查，它需要知道買方和標的是誰嗎？",
      briefA: "半份盡職調查清單，只有代號",
      briefB: "另外半份清單，加一封函件草稿",
      keepLabel: "買賣雙方的真實身分",
      outcome: "兩半清單拼回完整版，函件再補上真實的當事人。",
    },
    "01_private_code_context": {
      bad: "那家供應商現在握有你的 repo 樹、一把誤 commit 的 API key、客戶名稱、" +
           "還有你的競爭 roadmap。一次貼上，全部奉上。",
      sumOriginal: "完整 repo 工作情境：檔案樹、程式碼、內嵌金鑰、客戶與 roadmap 註記。",
      sumA: "最小 bug 重現——10 行片段加一條錯誤訊息，其他什麼都沒有。",
      sumB: "一個泛用的 API 文件任務——沒有 codebase、沒有內部細節。",
      keepKey: "secret_like_values",
      ask: "請 AI 幫你修一個 bug，它需要看到整個私有 repo 嗎？",
      briefA: "10 行程式片段和一條錯誤訊息",
      briefB: "一個泛用的 API 文件任務",
      keepLabel: "被 commit 進 repo 的 API key",
      outcome: "修正套回真正的檔案、金鑰標記為待輪替，內部模組不寫進公開文件。",
    },
    "03_supplier_switch": {
      bad: "那家供應商現在握有你的公司名稱、現有供應商是誰、降價目標、替換時程、" +
           "用量與單價、內部初選名單，還有談判底線。一次貼上，全部奉上。",
      sumOriginal: "一份替代供應商評估的完整內部工作檔。",
      sumA: "一個材料技術規格的整理任務——沒有公司名稱、沒有現有供應商、沒有替換計畫。",
      sumB: "一個價格與產能比較框架的整理任務——沒有用量、沒有單價、沒有時程。",
      keepKey: "walk_away_price",
      ask: "請 AI 幫你評估替代供應商，它需要知道你的談判底線嗎？",
      briefA: "材料技術規格的整理",
      briefB: "價格與產能的比較框架",
      keepLabel: "談判底線",
      outcome: "先向兩家初選廠商索取樣品與文件，再詢價；談判底線只在這一步補回。",
    },
  },
};

/* --------------------------- URL parameters --------------------------- */
function initialScenario() {
  const requested = PARAMS.get("scenario");
  return SCENARIOS.includes(requested) ? requested : DEFAULT_SCENARIO;
}

/* Query-only relative link: keeps the current path whatever sub-path the
 * site is mounted on, and carries scenario + from across a language switch. */
function langHref(lang) {
  const q = new URLSearchParams();
  q.set("lang", lang);
  q.set("scenario", EX || initialScenario());
  if (FROM_SITE) q.set("from", "site");
  return "?" + q.toString();
}

function renderLangSwitch() {
  const item = (lang, label) => {
    if (lang === LANG) {
      const b = document.createElement("b");
      b.textContent = label;
      return b;
    }
    const a = document.createElement("a");
    a.id = "lang-link";
    a.setAttribute("href", langHref(lang));
    a.textContent = label;
    return a;
  };
  const box = $("#langswitch");
  box.textContent = " · ";
  box.append(item("en", "EN"), " / ", item("zh", "中文"));
}

/* Only a visitor who arrived from the site's front page gets a way back to
 * it, and it is the front page in the visitor's language: the site root for
 * English, zh-tw/ for Traditional Chinese. Under `apl playground` the server
 * root redirects here, so the link would lead nowhere and is not rendered.
 * The language switch reloads the page, so this runs again with the new LANG. */
const BACK_HREF = { en: BASE, zh: BASE + "zh-tw/" };

function renderBackLink() {
  if (!FROM_SITE) return;
  const a = document.createElement("a");
  a.id = "back-to-site";
  a.setAttribute("href", BACK_HREF[LANG]);
  a.textContent = T.backToSite;
  const row = $("#back-to-site-row");
  row.replaceChildren(a);
  row.hidden = false;
}

function applyLang() {
  document.documentElement.lang = LANG === "zh" ? "zh-Hant" : "en";
  document.body.dataset.lang = LANG;
  renderLangSwitch();
  if (LANG === "en") return;  // English static text is already in the HTML
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const key = el.dataset.i18n;
    if (I18N.zh[key]) el.textContent = I18N.zh[key];
  });
  document.querySelectorAll("[data-i18n-html]").forEach(el => {
    const key = el.dataset.i18nHtml;
    if (I18N.zh[key]) el.innerHTML = I18N.zh[key];
  });
}

async function ftext(path) {
  const r = await fetch(BASE + path);
  if (!r.ok) throw new Error(path + " -> " + r.status);
  return (await r.text()).replace(/\r\n/g, "\n");
}
async function fjson(path) { return JSON.parse(await ftext(path)); }

/* ---------- canonicalization per RECEIPT_STANDARD.md section 2 ---------- */
function canonical(obj) {
  if (obj === null || typeof obj !== "object") return JSON.stringify(obj);
  if (Array.isArray(obj)) return "[" + obj.map(canonical).join(",") + "]";
  return "{" + Object.keys(obj).sort().map(
    k => JSON.stringify(k) + ":" + canonical(obj[k])).join(",") + "}";
}
async function sha256hex(text) {
  const buf = await crypto.subtle.digest("SHA-256",
    new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");
}
function pemToBytes(pem) {
  const b64 = pem.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  return Uint8Array.from(atob(b64), c => c.charCodeAt(0));
}
/* Ed25519 capability probe. Runs on every click and reads neither the receipt
 * nor the key, so a browser without Ed25519 shows the same card for the real
 * receipt and for the tampered copy. generateKey is the gate; the sign/verify
 * round trip also catches engines that expose the algorithm name but cannot
 * complete an operation. */
async function ed25519Supported() {
  try {
    if (!globalThis.crypto || !crypto.subtle) return false;
    const pair = await crypto.subtle.generateKey(
      { name: "Ed25519" }, false, ["sign", "verify"]);
    const probe = new TextEncoder().encode("apl-capability-probe");
    const sig = await crypto.subtle.sign({ name: "Ed25519" }, pair.privateKey, probe);
    return await crypto.subtle.verify({ name: "Ed25519" }, pair.publicKey, sig, probe);
  } catch (e) {
    return false;
  }
}

const KEY_ID_RE = /^[A-Za-z0-9._-]{1,64}$/;

/* Verification state machine; both buttons take this one path. Returns
 *   { state: "unsupported" }        probe failed, or importKey / verify threw
 *   { state: "key-error", detail }  the public key file could not be loaded
 *   { state: "fail", reason }       hash mismatch or invalid signature
 *   { state: "ok" }
 * Order: 1 capability -> 2 public key -> 3 hash -> 4 signature. */
async function verifyReceipt(receipt) {
  // 1. capability
  if (!(await ed25519Supported())) return { state: "unsupported" };
  // 2. public key: load the file, then import it
  let keyBytes;
  try {
    if (!KEY_ID_RE.test(String(receipt.signing_key_id)))
      throw new Error("signing_key_id is malformed");
    keyBytes = pemToBytes(await ftext("spec/" + receipt.signing_key_id + ".pem"));
  } catch (e) {
    return { state: "key-error", detail: String(e).slice(0, 120) };
  }
  let key;
  try {
    key = await crypto.subtle.importKey("spki", keyBytes,
      { name: "Ed25519" }, false, ["verify"]);
  } catch (e) {
    return { state: "unsupported" };
  }
  // 3. hash
  const body = {};
  for (const k of Object.keys(receipt))
    if (k !== "receipt_hash" && k !== "signature") body[k] = receipt[k];
  const recomputed = await sha256hex(canonical(body));
  if (recomputed !== receipt.receipt_hash)
    return { state: "fail", reason: "receipt_hash mismatch (content was modified)" };
  // 4. signature
  if (!receipt.signature || receipt.signature.alg !== "Ed25519")
    return { state: "fail", reason: "missing or non-Ed25519 signature" };
  let sig;
  try {
    sig = Uint8Array.from(atob(receipt.signature.value), c => c.charCodeAt(0));
  } catch (e) {
    return { state: "fail", reason: "signature is not valid base64" };
  }
  let ok;
  try {
    ok = await crypto.subtle.verify({ name: "Ed25519" }, key, sig,
      new TextEncoder().encode(receipt.receipt_hash));
  } catch (e) {
    return { state: "unsupported" };
  }
  return ok ? { state: "ok" } : { state: "fail", reason: "Ed25519 signature invalid" };
}

/* ------------------- sensitive-token highlighting ------------------- */
const esc = t => String(t ?? "").replace(/[&<>"]/g,
  c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

/* Fallback for scenarios without highlight_terms.json: Latin word tokens
 * taken from the local-only values. It does not mark CJK text, which is why
 * a CJK scenario must ship its own term list. */
function sensitiveTokens(localOnly) {
  const stop = new Set(["with", "from", "that", "this", "their", "before",
    "which", "believed", "signed", "local", "receipt", "value", "notes",
    "customer", "internal", "product", "market", "strategy", "developers",
    "startups", "founders", "tools", "sync", "engine", "pilot", "sites"]);
  const toks = new Set();
  for (const v of Object.values(localOnly)) {
    for (const t of String(v).split(/[^A-Za-z0-9._$/-]+/)) {
      if (t.length >= 5 && !stop.has(t.toLowerCase()) && /[A-Za-z]/.test(t))
        toks.add(t);
    }
  }
  return [...toks].sort((a, b) => b.length - a.length);
}

/* Marks every occurrence of every term. Matching runs on the raw text in a
 * single pass (longest term first) and each piece is escaped afterwards, so a
 * term may contain HTML or regex metacharacters and marks never nest. */
function highlight(text, tokens) {
  const needles = [...new Set(tokens)].filter(t => t)
    .sort((a, b) => b.length - a.length);
  if (!needles.length) return esc(text);
  const re = new RegExp(needles.map(
    t => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "g");
  let html = "", last = 0;
  for (const m of text.matchAll(re)) {
    html += esc(text.slice(last, m.index)) + "<mark>" + esc(m[0]) + "</mark>";
    last = m.index + m[0].length;
  }
  return html + esc(text.slice(last));
}

/* Same rule as tests/test_scenario_leak_strict.py: exact substring, case-
 * insensitive, no length floor, over local-only values and marked terms. */
function leakCheck(localOnly, terms, payloads) {
  const needles = Object.values(localOnly)
    .map(v => (typeof v === "string" ? v : String(v)))
    .concat(terms || [])
    .map(v => v.trim().toLowerCase())
    .filter(v => v);
  const lowered = payloads.map(p => p.toLowerCase());
  let hits = 0;
  for (const needle of needles)
    for (const text of lowered)
      if (text.includes(needle)) hits += 1;
  return hits;
}

/* ------------------------------ UI flow ------------------------------ */
const pct = x => (x * 100).toFixed(1) + "%";

function meterHTML(label, ratio) {
  return `<div class="meter"><span>${T.sees(esc(label), pct(ratio))}</span>
    <div class="bar"><i style="width:${Math.min(ratio * 100, 100)}%"></i></div></div>`;
}

function showTab(key) {
  for (const k of ["a", "b"]) {
    $("#tab-" + k).classList.toggle("sel", k === key);
    $("#tab-" + k).setAttribute("aria-selected", String(k === key));
    $("#page-" + k).hidden = k !== key;
  }
}

/* Steps unlock in order: 0 = none yet, 1..3 = that many steps done. */
function setStep(n) {
  STEP = n;
  document.body.dataset.step = String(n);
  for (const i of [1, 2, 3]) {
    $("#step-" + i + "-panel").hidden = n < i;
    $("#step-" + i + "-btn").disabled = n < i - 1;
    $("#step-" + i).classList.toggle("done", n >= i);
  }
}

async function fetchScenario(ex) {
  const dir = "examples/" + ex + "/";
  const [original, localOnly, payloadA, payloadB, receipt, tampered, view] =
    await Promise.all([
      ftext(dir + "input.original.example.txt"),
      fjson(dir + "local_only.json"),
      ftext(dir + "provider_a_payload.txt"),
      ftext(dir + "provider_b_payload.txt"),
      fjson(dir + "receipt.json"),
      fjson(dir + "tampered_receipt.example.json"),
      fjson(dir + "view.json"),
    ]);
  return { original, localOnly, payloadA, payloadB, receipt, tampered, view };
}

/* Fetch everything first, render only when all of it arrived: a failed
 * fixture shows the error banner and no half-filled stage. LOAD_SEQ makes
 * the last scenario the visitor picked win when responses arrive out of
 * order. */
async function loadExample(ex) {
  const seq = ++LOAD_SEQ;
  let data;
  try {
    data = await fetchScenario(ex);
  } catch (err) {
    if (seq !== LOAD_SEQ) return;
    $("#stage").hidden = true;
    delete document.body.dataset.scenario;
    showErrorBanner(String(err).slice(0, 120));
    STAGE_GEN += 1;
    VERIFY_SEQ += 1;
    EX = ex;  // the language link and the selection follow what was just picked
    DATA = VIEW = RECEIPT = TAMPERED = null;  // nothing of the old scenario stays reachable
    document.querySelectorAll(".choice").forEach(b =>
      b.classList.toggle("sel", b.dataset.ex === ex));
    renderLangSwitch();
    setStep(0);
    return;
  }
  if (seq !== LOAD_SEQ) return;
  EX = ex;
  DATA = data;
  VIEW = data.view;
  RECEIPT = data.receipt;
  TAMPERED = data.tampered;
  VERIFY_SEQ += 1;  // drop a verdict still in flight for the previous scenario
  render();
}

function renderAssessment() {
  const a = VIEW.assessment || {};
  $("#assessment-body").innerHTML = a.status === "assessed"
    ? `<p class="risk">${esc(T.residualRisk)} <b>${esc(a.residual_risk)}</b></p>` +
      `<p class="risk-note">${esc(a.residual_risk_note)}</p>` +
      `<p class="one-liner">${esc(T.assessFixed)}</p>`
    : `<p class="risk"><b>${esc(T.notAssessed)}</b></p>` +
      `<p class="one-liner">${esc(T.notAssessedSub)}</p>`;
}

function render() {
  const { original, localOnly, payloadA, payloadB } = DATA;
  const story = STORY[LANG][EX];
  document.querySelectorAll(".choice").forEach(b =>
    b.classList.toggle("sel", b.dataset.ex === EX));
  renderLangSwitch();

  /* ---- brief: what each side receives, at a glance (all plain text) ---- */
  $("#brief-ask").textContent = story.ask;
  $("#brief-a").textContent = story.briefA;
  $("#brief-b").textContent = story.briefB;
  $("#brief-keep-label").textContent = story.keepLabel;
  $("#brief-outcome").textContent = story.outcome;
  const keepValue = $("#brief-keep-value");
  const kept = Object.prototype.hasOwnProperty.call(localOnly, story.keepKey)
    ? localOnly[story.keepKey] : null;
  keepValue.textContent = kept === null ? "" : String(kept);
  keepValue.hidden = kept === null;

  /* ---- two columns ---- */
  const terms = VIEW.highlight_terms || sensitiveTokens(localOnly);
  $("#sum-original").textContent = story.sumOriginal + T.chars(original.length);
  $("#original").innerHTML = highlight(original, terms);
  $("#bad-consequence").textContent = story.bad;
  const exposure = Object.fromEntries(RECEIPT.single_provider_exposure.map(
    e => [e.provider_id, e.exposure_ratio]));
  $("#meter-a").innerHTML = meterHTML(T.provider("A"), exposure.mock_provider_a);
  $("#meter-b").innerHTML = meterHTML(T.provider("B"), exposure.mock_provider_b);
  $("#sum-a").textContent = story.sumA;
  $("#sum-b").textContent = story.sumB;
  $("#recv-a").textContent = payloadA;
  $("#recv-b").textContent = payloadB;
  $("#good-consequence").textContent = T.goodConsequence(
    pct(RECEIPT.max_single_provider_exposure), RECEIPT.local_only_hashes.length);
  showTab("a");

  /* ---- step 1: analyze disclosure ---- */
  $("#sum-local").textContent = T.sumLocal(VIEW.local_only_fields.length);
  $("#vault").innerHTML = VIEW.local_only_fields.map(
    k => `<span>${esc(k)}</span>`).join("");
  $("#localonly").textContent = Object.entries(localOnly)
    .map(([k, v]) => k + ":\n  " + v).join("\n\n");
  $("#signals").innerHTML = VIEW.preserved_task_signals.map(
    s => `<li>${esc(s)}</li>`).join("");

  /* ---- step 2: confirm what leaves ---- */
  const n = original.length;
  const routing = VIEW.payload_routing || {};
  $("#route-a").textContent = routing.mock_provider_a || "";
  $("#route-b").textContent = routing.mock_provider_b || "";
  $("#payload-a").textContent = payloadA;
  $("#payload-b").textContent = payloadB;
  $("#exp-a-label").innerHTML = T.charsOf(payloadA.length, pct(payloadA.length / n));
  $("#exp-b-label").innerHTML = T.charsOf(payloadB.length, pct(payloadB.length / n));
  $("#exp-a").style.width = Math.min(payloadA.length / n * 100, 100) + "%";
  $("#exp-b").style.width = Math.min(payloadB.length / n * 100, 100) + "%";
  const hits = leakCheck(localOnly, VIEW.highlight_terms, [payloadA, payloadB]);
  const leak = $("#leak-result");
  leak.className = hits ? "leak bad" : "leak ok";
  leak.textContent = hits ? T.leakFound(hits) : T.leakOk(
    Object.keys(localOnly).length, (VIEW.highlight_terms || []).length);

  /* ---- step 3: filled when the visitor runs it ---- */
  $("#answer-a").textContent = "";
  $("#answer-b").textContent = "";
  $("#rehydrated").textContent = "";

  /* ---- assessment + proof ---- */
  renderAssessment();
  $("#receiptmeta").innerHTML = [
    ["task", RECEIPT.task_type],
    ["masking_level", RECEIPT.masking_level],
    ["local_only_fields", T.fieldsOnly(RECEIPT.local_only_hashes.length)],
    ["receipt_hash", RECEIPT.receipt_hash],
    ["signature", RECEIPT.signature.alg + " / key: " + RECEIPT.signing_key_id],
  ].map(([k, v]) => `<div><b>${esc(k)}</b>: ${esc(String(v))}</div>`).join("");
  $("#receipt").textContent = JSON.stringify(RECEIPT, null, 2);
  const card = $("#verdict-card");
  card.hidden = true;
  card.className = "verdict-card";
  card.textContent = "";

  setStep(0);
  $("#stage").hidden = false;
  document.body.dataset.scenario = EX;
  STAGE_GEN += 1;
  const banner = $("#apl-error-banner");
  if (banner) banner.remove();  // a settled scenario means the page works
}

async function runStep3() {
  const gen = STAGE_GEN;
  const dir = "examples/" + EX + "/";
  const [answerA, answerB, rehydrated] = await Promise.all([
    ftext(dir + "mock_answer_a.txt"),
    ftext(dir + "mock_answer_b.txt"),
    ftext(dir + "final_rehydrated_answer.txt"),
  ]);
  if (gen !== STAGE_GEN) return;  // the stage was replaced or hidden while loading
  $("#answer-a").textContent = answerA;
  $("#answer-b").textContent = answerB;
  $("#rehydrated").textContent = rehydrated;
  setStep(3);
}

async function showVerdict(receipt, tampered) {
  const seq = ++VERIFY_SEQ;
  const card = $("#verdict-card");
  card.hidden = false;
  card.className = "verdict-card";
  card.textContent = T.verifying;
  let res;
  try {
    res = await verifyReceipt(receipt);
  } catch (e) {
    res = { state: "key-error", detail: String(e).slice(0, 120) };
  }
  if (seq !== VERIFY_SEQ) return;  // a newer click owns the card
  if (res.state === "key-error") {
    card.hidden = true;
    card.className = "verdict-card";
    card.textContent = "";
    showErrorBanner(res.detail);
  } else if (res.state === "unsupported") {
    card.className = "verdict-card unsupported";
    card.innerHTML = esc(T.verdictUnsupported) +
      "<small>" + esc(T.verdictUnsupportedSub) + "</small>";
  } else if (res.state === "ok") {
    card.className = "verdict-card ok";
    card.innerHTML = T.verdictOk + "<small>" + T.verdictOkSub + "</small>";
  } else {
    card.className = "verdict-card fail";
    card.innerHTML = T.verdictFail + "<small>" + esc(res.reason) +
      (tampered ? T.tamperNote : "") + "</small>";
  }
}

/* ---------- friendly failure banner (a trust product must not fail
 * silently; the classic cause is a stale cached app.js vs fresh HTML) ---- */
function showErrorBanner(detail) {
  if ($("#apl-error-banner")) return;
  const div = document.createElement("div");
  div.id = "apl-error-banner";
  div.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:99;" +
    "background:#b3261e;color:#fff;padding:10px 16px;font-size:14px;text-align:center";
  div.textContent = (LANG === "zh"
    ? "頁面載入出了問題——請按 Ctrl+F5 強制重新整理（通常是瀏覽器快取了舊版檔案）。"
    : "Something failed to load — press Ctrl+F5 to hard-refresh " +
      "(a stale cached file is the usual culprit).") +
    (detail ? "  [" + detail + "]" : "");
  document.body.prepend(div);
}
window.addEventListener("error", e => showErrorBanner(e.message));
window.addEventListener("unhandledrejection", e =>
  showErrorBanner(String(e.reason).slice(0, 120)));

document.querySelectorAll(".choice").forEach(b =>
  b.addEventListener("click", () => loadExample(b.dataset.ex)));
document.querySelectorAll(".tab").forEach(b =>
  b.addEventListener("click", () => showTab(b.dataset.tab)));
$("#step-1-btn").addEventListener("click", () => setStep(Math.max(STEP, 1)));
$("#step-2-btn").addEventListener("click", () => {
  if (STEP >= 1) setStep(Math.max(STEP, 2));
});
$("#step-3-btn").addEventListener("click", () => {
  if (STEP >= 2) runStep3().catch(err => showErrorBanner(String(err).slice(0, 120)));
});
$("#verify-good").addEventListener("click", () => showVerdict(RECEIPT, false));
$("#verify-bad").addEventListener("click", () => showVerdict(TAMPERED, true));

/* first paint: apply language, then load the requested (or default) scenario */
applyLang();
renderBackLink();
loadExample(initialScenario());
