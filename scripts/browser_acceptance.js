/* SPDX-License-Identifier: FSL-1.1-ALv2
 *
 * Browser acceptance run for the APL Sidecar web demo.
 *
 * How to run: open any page of the demo (the playground, or a front page of
 * the assembled site), open the developer tools console, paste this whole
 * file and press Enter. An agent driving a browser passes the file's text to
 * its "run JavaScript in the page" tool instead. Nothing is installed and
 * nothing leaves the page's own origin.
 *
 * What it does: opens the demo in same-origin 375x812 iframes, clicks through
 * every scenario in both interface languages and records one row per check.
 * When it finishes it prints a table and one summary line
 *     APL-ACCEPTANCE: <n> PASS / <n> FAIL / <n> SKIP | mode=... | <browser> | <root>
 * and leaves everything in window.__aplAcceptanceResult
 * ({ summary, mode, browser, root, rows, report }); `report` is plain text
 * meant to be pasted into the pull request's acceptance comment.
 *
 * Two delivery modes are detected automatically:
 *   local  the server started by `apl playground` (its root redirects to the
 *          playground, so there is no front page; front-page rows are SKIP)
 *   pages  a static server over the directory written by
 *          scripts/build_pages_site.py (English front page at the root,
 *          Traditional Chinese front page at zh-tw/)
 *
 * How a state is judged: the playground sets document.body.dataset.scenario
 * to the loaded scenario id after a complete render, and
 * document.body.dataset.step to 0..3 for the number of unlocked steps.
 *
 * Row ids: 2, 3, 3b, 4, 6, 7, 10a-10f are the acceptance items of the design
 * document; 5.6 rows cover its error handling; R1-R5 are robustness checks;
 * 11 rows check the first-screen brief and the headline wording. */
(async () => {
  "use strict";
  const SCENARIOS = ["00_private_matter", "01_private_code_context",
                     "03_supplier_switch"];
  const ASSESSED = "00_private_matter";
  const RISK_WORDS = ["LOW", "MEDIUM", "HIGH", "N/A", "低風險", "中風險", "高風險"];
  const CLAIM = { zh: "人工引導遮罩與策展 payload",
                  en: "user-guided masking and curated provider payloads" };
  /* First-screen brief: the local-only field each scenario shows, and the old
   * headline words that must not appear anywhere on the page. */
  const KEEP_KEY = { "00_private_matter": "parties", "01_private_code_context": "secret_like_values",
                     "03_supplier_switch": "walk_away_price" };
  const HOOK_WORD = { en: "Intent isolation", zh: "意圖隔離" };
  const BANNED_WORDS = ["Private Mode", "無痕"];
  const BRIEF_IDS = ["brief-ask", "brief-a", "brief-b", "brief-keep-label", "brief-keep-value",
                     "brief-outcome"];
  const NOT_ASSESSED = { zh: "未評估", en: "Not assessed" };
  const REPO_URL = "https://github.com/OIA-LAB/apl-sidecar";
  const W = 375, H = 812, MIN = 44;
  const MARKER = "/app/local_playground/";
  const BACK = { en: "../../", zh: "../../zh-tw/" };
  const BACK_SEL = 'a[href="../../"],a[href="../../zh-tw/"]';
  const HTML_LANG = { en: "en", zh: "zh-Hant" };

  const ua = navigator.userAgent;
  const pick = (re, name) => { const m = re.exec(ua); return m ? name + " " + m[1] : null; };
  const BROWSER = pick(/Edg\/([\d.]+)/, "Edge") || pick(/Firefox\/([\d.]+)/, "Firefox") ||
    pick(/Chrome\/([\d.]+)/, "Chrome") || pick(/Version\/([\d.]+).*Safari/, "Safari") || ua;
  const IS_SAFARI = BROWSER.startsWith("Safari");

  const rows = [];
  const add = (id, item, ok, detail) => rows.push({
    id, item, result: ok === null ? "SKIP" : ok ? "PASS" : "FAIL",
    detail: detail === undefined ? "" : String(detail) });
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function waitFor(test, ms = 8000) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      try { const value = test(); if (value) return value; } catch (e) { /* mid-navigation */ }
      await sleep(40);
    }
    return null;
  }
  async function group(id, name, fn) {
    try { await fn(); }
    catch (e) { add(id, name + " (exception)", false, String(e).slice(0, 200)); }
  }

  /* ---- where the site is mounted, and which delivery this is ---- */
  const at = location.pathname.indexOf(MARKER);
  const rootPath = at >= 0 ? location.pathname.slice(0, at + 1)
    : location.pathname.replace(/[^/]*$/, "").replace(/zh-tw\/$/, "");
  const ROOT = location.origin + rootPath;
  const PLAY = ROOT + "app/local_playground/";
  let mode = "local";
  try {
    const response = await fetch(ROOT, { cache: "no-store" });
    const text = await response.text();
    if (response.ok && !new URL(response.url).pathname.includes(MARKER) &&
        text.includes('id="scenarios"')) mode = "pages";
  } catch (e) { /* stays local */ }
  const playUrl = (id, lang, extra = "") =>
    PLAY + "?scenario=" + id + "&lang=" + lang + extra;

  /* ---- iframe helpers ---- */
  async function open(url) {
    const frame = document.createElement("iframe");
    frame.style.cssText = "position:fixed;left:0;top:0;width:" + W + "px;height:" + H +
      "px;border:0;opacity:0.01;pointer-events:none;z-index:-1";
    const loaded = new Promise(resolve =>
      frame.addEventListener("load", resolve, { once: true }));
    frame.src = url;
    document.body.appendChild(frame);
    await loaded;
    return frame;
  }
  const doc = frame => frame.contentDocument;
  const win = frame => frame.contentWindow;
  const banner = frame => doc(frame).querySelector("#apl-error-banner");
  const rendered = (frame, id) => waitFor(() =>
    doc(frame).body && doc(frame).body.dataset.scenario === id);
  const classes = name => String(name).split(/\s+/);
  const state = name => ["ok", "fail", "unsupported"].filter(
    k => classes(name).includes(k)).join("+") || "none";
  async function verdict(frame, button) {
    const d = doc(frame);
    d.querySelector(button).click();
    await waitFor(() => state(d.querySelector("#verdict-card").className) !== "none" ||
                        d.querySelector("#apl-error-banner"));
    return d.querySelector("#verdict-card").className;
  }
  const tooSmall = elements => elements.map(el => {
    const r = el.getBoundingClientRect();
    return [el.id || el.textContent.trim().slice(0, 16), Math.round(r.width), Math.round(r.height)];
  }).filter(x => x[1] < MIN || x[2] < MIN);
  const foreignRequests = frame => win(frame).performance.getEntriesByType("resource")
    .map(e => e.name).concat([win(frame).location.href])
    .filter(u => new URL(u).origin !== location.origin);
  const linkValues = d => [...d.querySelectorAll("[href],[src]")].map(
    el => el.getAttribute("href") ?? el.getAttribute("src"));

  /* ---- one full round of one scenario in one language: items 2 3 4 6 7 ---- */
  async function round(id, lang) {
    const tag = id + " " + lang;
    const frame = await open(playUrl(id, lang));
    await waitFor(() => banner(frame) || doc(frame).body.dataset.scenario === id);
    const d = doc(frame);
    add("2", "loaded with no error banner: " + tag,
        d.body.dataset.scenario === id && !banner(frame));
    add("6", "before any click: panels hidden, steps 2 and 3 locked: " + tag,
        [1, 2, 3].every(n => d.querySelector("#step-" + n + "-panel").hidden) &&
        !d.querySelector("#step-1-btn").disabled &&
        d.querySelector("#step-2-btn").disabled && d.querySelector("#step-3-btn").disabled &&
        d.querySelector("#verdict-card").hidden && d.body.dataset.step === "0");
    const brief = d.querySelector("#brief");
    add("11", "first-screen brief visible after load: " + tag,
        !!brief && brief.offsetParent !== null && brief.getBoundingClientRect().height > 0);
    const empty = BRIEF_IDS.filter(n => !d.querySelector("#" + n) ||
                                        !d.querySelector("#" + n).textContent.trim());
    add("11", "brief question, both providers, kept label, kept value and outcome are filled: " + tag,
        empty.length === 0, empty.join(" "));
    const keepFixture = await (await fetch(
      ROOT + "examples/" + id + "/local_only.json", { cache: "no-store" })).json();
    const keepShown = d.querySelector("#brief-keep-value");
    add("11", "brief kept value equals local_only.json[" + KEEP_KEY[id] + "]: " + tag,
        !!keepShown && keepShown.textContent === String(keepFixture[KEEP_KEY[id]]),
        keepShown ? keepShown.textContent.slice(0, 60) : "missing");
    add("11", "headline carries " + HOOK_WORD[lang] + ": " + tag,
        d.querySelector("h1").textContent.includes(HOOK_WORD[lang]),
        d.querySelector("h1").textContent);
    const shown = d.body.innerText;
    const banned = BANNED_WORDS.filter(word => shown.includes(word));
    add("11", "visible text has no Private Mode or 無痕: " + tag, banned.length === 0, banned.join(" "));
    const widths = { loaded: d.documentElement.scrollWidth };
    for (const n of [1, 2, 3]) {
      d.querySelector("#step-" + n + "-btn").click();
      await waitFor(() => d.body.dataset.step === String(n));
      add("6", "step " + n + " panel shown after one click: " + tag,
          d.querySelector("#step-" + n + "-panel").hidden === false &&
          d.body.dataset.step === String(n));
      widths["step" + n] = d.documentElement.scrollWidth;
    }
    const good = await verdict(frame, "#verify-good");
    add("6", "verdict card shown after verify-good: " + tag,
        d.querySelector("#verdict-card").hidden === false);
    widths["verify-good"] = d.documentElement.scrollWidth;
    const bad = await verdict(frame, "#verify-bad");
    add("6", "verdict card shown after verify-bad: " + tag,
        d.querySelector("#verdict-card").hidden === false);
    widths["verify-bad"] = d.documentElement.scrollWidth;
    add("6", "scrollWidth <= " + W + " in every state: " + tag,
        Object.values(widths).every(w => w <= W), JSON.stringify(widths));
    const small = tooSmall(["#step-1-btn", "#step-2-btn", "#step-3-btn", "#verify-good",
                            "#verify-bad"].map(s => d.querySelector(s)));
    add("6", "step and verify buttons at least " + MIN + "x" + MIN + ": " + tag,
        small.length === 0, JSON.stringify(small));

    const g = state(good), b = state(bad);
    const combo = g === "ok" && b === "fail" ? "supported"
      : g === "unsupported" && b === "unsupported" ? "unsupported" : "INVALID";
    const accepted = IS_SAFARI ? combo !== "INVALID" : combo === "supported";
    add("3", BROWSER + " | " + tag + " | verify-good -> " + g, accepted, combo);
    add("3", BROWSER + " | " + tag + " | verify-bad -> " + b, accepted, combo);

    const text = d.body.innerText;
    add("7", "claim sentence in visible text: " + tag, text.includes(CLAIM[lang]));
    if (id === ASSESSED) {
      add("7", "MEDIUM in visible text: " + tag, text.includes("MEDIUM"));
    } else {
      const found = RISK_WORDS.filter(word => text.includes(word));
      add("7", '"' + NOT_ASSESSED[lang] + '" visible and no risk level: ' + tag,
          text.includes(NOT_ASSESSED[lang]) && found.length === 0, found.join(" "));
    }
    const foreign = foreignRequests(frame);
    add("4", "every request stayed on the page origin: " + tag, foreign.length === 0,
        foreign.length ? foreign.join(" ")
          : win(frame).performance.getEntriesByType("resource").length + " requests");
    const absolute = linkValues(d).filter(v => v.startsWith("/") || /^[a-z][a-z0-9+.-]*:/i.test(v));
    add("10e", "no absolute link or resource path at run time: " + tag,
        absolute.length === 0, absolute.join(" "));
    add("2", "still no error banner after the full round: " + tag, !banner(frame));
    frame.remove();
  }
  for (const id of SCENARIOS)
    for (const lang of ["zh", "en"])
      await group("2", "round " + id + " " + lang, () => round(id, lang));

  /* ---- 3b: capability probe rejected -> six unsupported cards ---- */
  await group("3b", "generateKey rejected", async () => {
    const frame = await open(playUrl(SCENARIOS[0], "en"));
    await rendered(frame, SCENARIOS[0]);
    win(frame).crypto.subtle.generateKey = () => Promise.reject(new Error("no ed25519"));
    for (const id of SCENARIOS) {
      doc(frame).querySelector('.choice[data-ex="' + id + '"]').click();
      await rendered(frame, id);
      await sleep(150);
      for (const button of ["#verify-good", "#verify-bad"]) {
        const name = await verdict(frame, button);
        add("3b", "generateKey rejected | " + id + " | " + button + " -> " + state(name),
            state(name) === "unsupported");
      }
    }
    frame.remove();
  });

  /* ---- 5.6: error handling ---- */
  await group("5.6", "public key cannot be loaded", async () => {
    const frame = await open(playUrl(SCENARIOS[0], "en"));
    await rendered(frame, SCENARIOS[0]);
    const w = win(frame), original = w.fetch.bind(w);
    w.fetch = (url, ...rest) => String(url).endsWith(".pem")
      ? Promise.resolve(new w.Response("", { status: 404 })) : original(url, ...rest);
    const name = await verdict(frame, "#verify-good");
    add("5.6", "key file 404 -> banner shown, verdict card hidden again",
        !!banner(frame) && doc(frame).querySelector("#verdict-card").hidden === true &&
        state(name) === "none", name);
    frame.remove();
  });
  await group("5.6", "fixture cannot be loaded", async () => {
    const frame = await open(playUrl(SCENARIOS[0], "en"));
    await rendered(frame, SCENARIOS[0]);
    const w = win(frame), original = w.fetch.bind(w);
    w.fetch = (url, ...rest) => String(url).endsWith("view.json")
      ? Promise.resolve(new w.Response("", { status: 404 })) : original(url, ...rest);
    doc(frame).querySelector('.choice[data-ex="' + SCENARIOS[1] + '"]').click();
    await waitFor(() => banner(frame));
    add("5.6", "fixture 404 -> banner shown and no half-rendered stage",
        !!banner(frame) && doc(frame).querySelector("#stage").hidden === true &&
        doc(frame).body.dataset.scenario === undefined);
    frame.remove();
  });

  /* ---- 10: install entry, deep links, front pages ---- */
  await group("10b", "from=site link", async () => {
    for (const lang of ["zh", "en"]) {
      const frame = await open(playUrl(SCENARIOS[lang === "zh" ? 2 : 0], lang, "&from=site"));
      await rendered(frame, SCENARIOS[lang === "zh" ? 2 : 0]);
      const links = doc(frame).querySelectorAll(BACK_SEL);
      add("10b", "from=site lang=" + lang + ": exactly one back link, href " + BACK[lang],
          links.length === 1 && links[0].id === "back-to-site" &&
          links[0].getAttribute("href") === BACK[lang] && links[0].offsetParent !== null,
          links.length ? links[0].getAttribute("href") : 0);
      add("6", "from=site lang=" + lang + ": the back link is at least " + MIN + "px tall",
          links.length === 1 && links[0].getBoundingClientRect().height >= MIN);
      if (mode === "pages" && links.length === 1) {
        links[0].click();
        const home = await waitFor(() => doc(frame).querySelector("#scenarios"));
        add("10b", "lang=" + lang + ": the link returns to the front page in " + lang,
            !!home && win(frame).location.href === ROOT + (lang === "zh" ? "zh-tw/" : "") &&
            doc(frame).documentElement.lang === HTML_LANG[lang], win(frame).location.href);
      } else {
        add("10b", "lang=" + lang + ": the link returns to the front page in " + lang, null,
            "local mode: the server root redirects back to the playground");
      }
      frame.remove();
    }
  });
  await group("10c", "no from parameter", async () => {
    for (const extra of ["", "&from=elsewhere", "&from="]) {
      const frame = await open(playUrl(SCENARIOS[0], "zh", extra));
      await rendered(frame, SCENARIOS[0]);
      add("10c", 'no back link when the query ends with "' + extra + '"',
          doc(frame).querySelectorAll(BACK_SEL).length === 0 &&
          doc(frame).querySelector("#back-to-site-row").hidden === true);
      frame.remove();
    }
  });
  await group("10d", "language switch keeps parameters", async () => {
    const frame = await open(playUrl(SCENARIOS[2], "zh", "&from=site"));
    await rendered(frame, SCENARIOS[2]);
    for (const [to, back] of [["en", BACK.en], ["zh", BACK.zh]]) {
      const link = doc(frame).querySelector("#lang-link");
      const raw = link.getAttribute("href");
      link.click();
      await waitFor(() => doc(frame).body.dataset.lang === to &&
                          doc(frame).body.dataset.scenario === SCENARIOS[2]);
      const query = new URLSearchParams(win(frame).location.search);
      add("10d", "switch to " + to + ": the URL keeps scenario and from=site",
          query.get("scenario") === SCENARIOS[2] && query.get("from") === "site" &&
          query.get("lang") === to && raw.startsWith("?"), win(frame).location.search);
      const links = doc(frame).querySelectorAll(BACK_SEL);
      add("10d", "switch to " + to + ": the back link follows the language, href " + back,
          links.length === 1 && links[0].getAttribute("href") === back,
          links.length ? links[0].getAttribute("href") : 0);
    }
    frame.remove();
  });
  if (mode === "pages") {
    async function frontPage(lang) {
      const rel = lang === "zh" ? "zh-tw/" : "";
      const label = (lang === "zh" ? "Chinese" : "English") + " front page";
      const response = await fetch(ROOT + rel, { cache: "no-store" });
      add("10a", label + ": " + (rel || "site root") + " answers 200", response.status === 200,
          response.status);
      const frame = await open(ROOT + rel);
      const d = doc(frame);
      add("10a", label + ": html lang is " + HTML_LANG[lang], d.documentElement.lang === HTML_LANG[lang],
          d.documentElement.lang);
      const prefix = (lang === "zh" ? "../" : "") + "app/local_playground/?scenario=";
      const entries = [...d.querySelectorAll("a.entry")].map(a => a.getAttribute("href"));
      const query = h => new URLSearchParams(h.split("?")[1]);
      add("10a", label + ": three entry links, one per scenario id, lang=" + lang + " and from=site",
          entries.length === 3 && SCENARIOS.every(id => entries.filter(h =>
            h.startsWith(prefix) && query(h).get("scenario") === id &&
            query(h).get("lang") === lang && query(h).get("from") === "site").length === 1),
          entries.join(" "));
      add("10a", label + ": the shared stylesheet is applied (dark page background)",
          win(frame).getComputedStyle(d.body).backgroundColor === "rgb(5, 8, 20)",
          win(frame).getComputedStyle(d.body).backgroundColor);
      add("6", label + ": scrollWidth <= " + W, d.documentElement.scrollWidth <= W,
          d.documentElement.scrollWidth);
      const small = tooSmall([...d.querySelectorAll("a")]);
      add("6", label + ": every link at least " + MIN + "x" + MIN, small.length === 0,
          JSON.stringify(small));
      const foreign = foreignRequests(frame);
      add("4", label + ": every request stayed on the page origin",
          foreign.length === 0, foreign.join(" "));
      const absolute = linkValues(d).filter(
        v => v.startsWith("/") || /^[a-z][a-z0-9+.-]*:/i.test(v));
      add("10e", label + ": the repository URL is the only absolute link",
          absolute.length > 0 && absolute.every(v => v === REPO_URL), absolute.join(" "));
      add("4", label + ": no script, image or frame, and only stylesheet and alternate links",
          d.querySelectorAll("script,img,iframe").length === 0 &&
          [...d.querySelectorAll("link")].every(l => ["stylesheet", "alternate"].includes(l.rel)));
      frame.remove();
      for (const id of SCENARIOS) {
        const entry = await open(ROOT + rel);
        [...doc(entry).querySelectorAll("a.entry")].find(a =>
          (a.getAttribute("href") || "").includes("scenario=" + id + "&")).click();
        const ok = await rendered(entry, id);
        add("10a", label + ": entry link opens " + id + " in " + (lang === "zh" ? "Chinese" : "English") +
            " with no error banner",
            !!ok && !banner(entry) && doc(entry).body.dataset.lang === lang &&
            new URLSearchParams(win(entry).location.search).get("from") === "site");
        entry.remove();
      }
    }
    await group("10a", "English front page", () => frontPage("en"));
    await group("10a", "Chinese front page", () => frontPage("zh"));
    await group("10f", "front-page language switch", async () => {
      for (const [from, to] of [["en", "zh"], ["zh", "en"]]) {
        const frame = await open(ROOT + (from === "zh" ? "zh-tw/" : ""));
        const link = doc(frame).querySelector(".langswitch a");
        link.click();
        const arrived = await waitFor(() =>
          win(frame).location.href === ROOT + (to === "zh" ? "zh-tw/" : "") &&
          doc(frame).querySelector("#scenarios"));
        add("10f", "the " + from + " page switches to the " + to + " page",
            !!arrived && doc(frame).documentElement.lang === HTML_LANG[to],
            win(frame).location.href);
        frame.remove();
      }
    });
  } else {
    for (const item of ["English front page: loads, entries, layout, requests, links (items 4, 6, 10a, 10e)",
                        "Chinese front page: loads, entries, layout, requests, links (items 4, 6, 10a, 10e)",
                        "front-page language switch (item 10f)"])
      add(item.includes("switch") ? "10f" : "10a", item, null,
          "local mode has no front page; run again in pages mode");
  }

  /* ---- robustness ---- */
  await group("R1", "scenario parameter", async () => {
    const hostile = encodeURIComponent('"><img src=x onerror="window.__aplProbe=1">');
    for (const [label, value] of [["unknown id", "does_not_exist"], ["hostile markup", hostile],
                                  ["three-way scenario not offered", "02_market_entry_three_way"]]) {
      const frame = await open(PLAY + "?scenario=" + value + "&lang=zh&from=" + value);
      await waitFor(() => banner(frame) || doc(frame).body.dataset.scenario);
      const href = doc(frame).querySelector("#lang-link").getAttribute("href");
      add("R1", "scenario=" + label + " falls back to the default scenario",
          doc(frame).body.dataset.scenario === SCENARIOS[0] && !banner(frame) &&
          win(frame).__aplProbe === undefined && !/[<>"]/.test(href) &&
          doc(frame).querySelectorAll(BACK_SEL).length === 0 &&
          doc(frame).querySelectorAll("#stage img").length === 0, href);
      frame.remove();
    }
  });
  await group("R2", "rapid switching", async () => {
    const frame = await open(playUrl(SCENARIOS[0], "en"));
    await rendered(frame, SCENARIOS[0]);
    const d = doc(frame);
    for (const id of [SCENARIOS[2], SCENARIOS[0], SCENARIOS[2], SCENARIOS[1]])
      d.querySelector('.choice[data-ex="' + id + '"]').click();
    await rendered(frame, SCENARIOS[1]);
    await sleep(600);
    const expected = (await (await fetch(
      ROOT + "examples/" + SCENARIOS[1] + "/input.original.example.txt")).text())
      .replace(/\r\n/g, "\n");
    add("R2", "four rapid scenario clicks: the last one wins, content matches",
        d.body.dataset.scenario === SCENARIOS[1] && d.body.dataset.step === "0" &&
        d.querySelector("#original").textContent === expected &&
        d.querySelector(".choice.sel").dataset.ex === SCENARIOS[1] && !banner(frame));
    d.querySelector("#verify-bad").click();
    const name = await verdict(frame, "#verify-good");
    await sleep(400);
    const final = state(d.querySelector("#verdict-card").className);
    add("R2", "two rapid verify clicks: the later click owns the card",
        state(name) === final && (final === "ok" || final === "unsupported"), final);
    frame.remove();
  });
  await group("R3", "no crypto.subtle", async () => {
    const frame = await open(playUrl(SCENARIOS[0], "en"));
    await rendered(frame, SCENARIOS[0]);
    try {
      Object.defineProperty(win(frame).crypto, "subtle",
        { value: undefined, configurable: true });
    } catch (e) {
      add("R3", "crypto.subtle missing -> unsupported", null, "cannot simulate: " + e);
      frame.remove();
      return;
    }
    const good = state(await verdict(frame, "#verify-good"));
    const bad = state(await verdict(frame, "#verify-bad"));
    add("R3", "crypto.subtle missing -> both buttons show unsupported",
        good === "unsupported" && bad === "unsupported" && !banner(frame), good + " / " + bad);
    frame.remove();
  });
  await group("R4", "highlight metacharacters", async () => {
    const frame = await open(playUrl(SCENARIOS[0], "en"));
    await rendered(frame, SCENARIOS[0]);
    const html = win(frame).highlight("a <b> (c) $1 abc a.c & [x]",
                                      ["<b>", "(c)", "$1", "a.c", "[x]", ""]);
    add("R4", "terms with HTML and regex metacharacters are escaped and matched literally",
        html === "a <mark>&lt;b&gt;</mark> <mark>(c)</mark> <mark>$1</mark> abc " +
                 "<mark>a.c</mark> &amp; <mark>[x]</mark>", html);
    const marks = await (async () => {
      doc(frame).querySelector('.choice[data-ex="' + SCENARIOS[2] + '"]').click();
      await rendered(frame, SCENARIOS[2]);
      return doc(frame).querySelectorAll("#original mark").length;
    })();
    add("R4", "the Chinese scenario marks its terms in the original task", marks > 0, marks);
    add("R4", "no marked term appears in what the providers receive",
        doc(frame).querySelectorAll("#recv-a mark, #recv-b mark").length === 0 &&
        doc(frame).querySelector("#leak-result").className === "leak ok");
    frame.remove();
  });
  await group("R5", "index.html form of the address", async () => {
    const frame = await open(PLAY + "index.html?scenario=" + SCENARIOS[1] + "&lang=zh");
    await rendered(frame, SCENARIOS[1]);
    doc(frame).querySelector("#lang-link").click();
    await waitFor(() => doc(frame).body.dataset.lang === "en" &&
                        doc(frame).body.dataset.scenario === SCENARIOS[1]);
    add("R5", "…/index.html?… loads, and the language link stays on index.html",
        win(frame).location.pathname.endsWith(MARKER + "index.html") &&
        doc(frame).body.dataset.scenario === SCENARIOS[1] && !banner(frame),
        win(frame).location.pathname + win(frame).location.search);
    frame.remove();
  });

  /* ---- report ---- */
  const count = kind => rows.filter(r => r.result === kind).length;
  const summary = "APL-ACCEPTANCE: " + count("PASS") + " PASS / " + count("FAIL") +
    " FAIL / " + count("SKIP") + " SKIP | mode=" + mode + " | " + BROWSER + " | " + ROOT;
  const report = [summary].concat(rows.map(r =>
    r.result + " | " + r.id + " | " + r.item + (r.detail ? " | " + r.detail : ""))).join("\n");
  window.__aplAcceptanceResult = { summary, mode, browser: BROWSER, root: ROOT, rows, report };
  console.table(rows);
  console.log(report);
  return summary;
})();
