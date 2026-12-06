"use strict";
// SPDX-License-Identifier: GPL-3.0-only
// 黑夜君臨 遺物詞條抽選 — front end (talks to nrrelic/ui_server.py)

const HEROES = [
  ["Wylder", "追蹤者"], ["Guardian", "守護者"], ["Ironeye", "鐵之眼"], ["Duchess", "女爵"], ["Raider", "無賴"],
  ["Revenant", "復仇者"], ["Recluse", "隱士"], ["Executor", "執行者"], ["Scholar", "學者"], ["Undertaker", "送葬者"],
];
const slotInfo = (mode, i) => mode === "normal" ? [t("細膩／端正／遼闊都會有"), t("端正／遼闊會有"), t("只有遼闊會有")][i] : "";

const S = {
  effects: [], idx: new Map(), mode: "normal", dlc: true, lang: "en", catalog: {}, hero: "", categoryGroups: [],
  slots: [null, null, null], curses: [null, null, null],
  groups: { shop103: true, shop102: true, reward: true, deep102: true, deep103: true },
  groupLabels: {}, normalGroups: [], deepGroups: [],
  presets: [], check: null, lastSim: null, audit: null, vessels: [], relics: {}, combos: [], simStale: false, baseLoaded: false, liveSupported: false,
};

// UI language: source strings are Traditional Chinese; /api/init sends the English table when the language is English
// (same scheme as nrrelic/i18n.py). t("... {n} ...", { n: 3 }) translates, then fills the placeholders.
function t(text, params) {
  let r = Object.prototype.hasOwnProperty.call(S.catalog, text) ? S.catalog[text] : text;
  if (params) r = r.replace(/\{(\w+)\}/g, (m, k) => (k in params ? params[k] : m));
  return r;
}

const DYNAMIC_CONTAINERS = new Set([
  "slots", "checks", "order", "groups", "preset-select", "lang",
  "messages", "backup-info", "backup-list", "base-info", "live-hint", "audit", "save-files",
  "verdict", "base-badge", "disc-title", "disc-text", "disc-short",
  "confirm-title", "confirm-msg",
  "lib-char", "lib-count", "lib-kind", "lib-colors", "lib-status", "lib-cat", "lib-hero", "lib-list", "lib-detail",
  "combo-select", "combo-hero", "combo-vessel", "combo-issues", "combo-normal", "combo-deep", "combo-summary",
  "saved-select", "saved-info", "saved-issues", "saved-normal", "saved-deep", "saved-summary", "saved-hint",
  "chooser-title", "chooser-list", "popup-menu",
]);
const staticCaptures = { text: [], attrs: [], title: "" };

function captureStaticTexts() {
  staticCaptures.title = document.title;
  const inDynamic = (node) => {
    for (let p = node.parentElement; p; p = p.parentElement) {
      if (p.id && DYNAMIC_CONTAINERS.has(p.id)) return true;
    }
    return false;
  };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const k = n.nodeValue.trim();
    if (k && !inDynamic(n)) staticCaptures.text.push({ node: n, orig: n.nodeValue, key: k });
  }
  document.querySelectorAll("[placeholder], [title]").forEach((x) => {
    for (const attr of ["placeholder", "title"]) {
      const v = x.getAttribute(attr);
      if (v) staticCaptures.attrs.push({ el: x, attr, orig: v, key: v.trim() });
    }
  });
}

function applyStaticTranslations() {
  const tr = (orig, key) => (S.lang === "en" && S.catalog[key] ? orig.replace(key, S.catalog[key]) : orig);
  for (const x of staticCaptures.text) x.node.nodeValue = tr(x.orig, x.key);
  for (const x of staticCaptures.attrs) x.el.setAttribute(x.attr, tr(x.orig, x.key));
  document.title = tr(staticCaptures.title, staticCaptures.title.trim());
  document.documentElement.lang = S.lang === "en" ? "en" : "zh-Hant";
}

const $ = (sel) => document.querySelector(sel);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== null && v !== false) e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat()) if (k !== null && k !== undefined) e.append(k.nodeType ? k : document.createTextNode(k));
  return e;
};

async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok || j.error) throw new Error(j.error || `HTTP ${r.status}`);
  return j;
}

// ------------------------------------------------------------------ custom modal (replaces native confirm/prompt)
function showModal({ title, message, inputDefault = null, okText }) {
  return new Promise((resolve) => {
    const modal = $("#confirm-modal");
    const inp = $("#confirm-input");
    $("#confirm-title").textContent = title;
    $("#confirm-msg").textContent = message;
    $("#confirm-ok").textContent = okText || t("確定");
    $("#confirm-cancel").textContent = t("取消");
    const withInput = inputDefault !== null;
    inp.classList.toggle("hidden", !withInput);
    if (withInput) inp.value = inputDefault;
    modal.classList.remove("hidden");

    const cleanup = (val) => {
      modal.classList.add("hidden");
      $("#confirm-ok").onclick = null;
      $("#confirm-cancel").onclick = null;
      inp.onkeydown = null;
      modal.onclick = null;
      document.removeEventListener("keydown", onEsc);
      resolve(val);
    };
    const submit = () => cleanup(withInput ? inp.value.trim() : true);
    const onEsc = (ev) => { if (ev.key === "Escape") cleanup(withInput ? null : false); };
    $("#confirm-ok").onclick = submit;
    $("#confirm-cancel").onclick = () => cleanup(withInput ? null : false);
    modal.onclick = (ev) => { if (ev.target === modal) cleanup(withInput ? null : false); };
    inp.onkeydown = (ev) => { if (ev.key === "Enter") submit(); };
    document.addEventListener("keydown", onEsc);
    if (withInput) setTimeout(() => inp.focus(), 0);
    else setTimeout(() => $("#confirm-ok").focus(), 0);
  });
}

// ------------------------------------------------------------------ effect helpers
const nameOf = (e) => (e && (S.lang === "en" ? (e.name_en || e.name_zh_tw) : (e.name_zh_tw || e.name_en))) || "?";
const otherName = (e) => (S.lang === "en" ? e.name_zh_tw : e.name_en) || "";
const heroName = (h) => (S.lang === "en" ? h : (HEROES.find((x) => x[0] === h) || [h, h])[1]);
const isHeroEffect = (e) => e.heroes.length > 0 && e.heroes.length < 10;
// Nightfarer filter: "" = all, "_common" = effects every Nightfarer can roll, else that Nightfarer's effects
const heroMatch = (e, hero) => !hero || (hero === "_common" ? !isHeroEffect(e) : e.heroes.length < 10 && e.heroes.includes(hero));
const heroTag = (e) => isHeroEffect(e) ? e.heroes.map(heroName).join("/") : "";

function positivePool() {
  return S.effects.filter((e) => !e.isCurse && (S.mode === "normal"
    ? e.pools.includes("normal")
    : e.pools.some((p) => p === "deepA" || p === "deepB" || p === "deepC")));
}
const cursePool = () => S.effects.filter((e) => e.isCurse);

// deep relics: a curse belongs to an A-pool slot; an empty slot may carry one too (random A effect)
const curseAllowed = (i) => S.mode === "deep" && (S.slots[i] === null || S.idx.get(S.slots[i]).needsCurse);

function chosenIds() {
  const pos = S.slots.filter((x) => x !== null);
  const cur = S.slots.map((x, i) => (curseAllowed(i) ? S.curses[i] : null)).filter((x) => x !== null);
  return { effects: pos, curses: cur };
}

// why `e` cannot go into slot `self` (another positive slot) or curse slot
function conflictReason(e, skip) {
  const others = [];
  S.slots.forEach((id, i) => { if (id !== null && !(skip.kind === "slot" && skip.i === i)) others.push([id, t("詞條 {n}", { n: i + 1 })]); });
  if (S.mode === "deep") S.curses.forEach((id, i) => {
    if (id !== null && curseAllowed(i) && !(skip.kind === "curse" && skip.i === i))
      others.push([id, t("負面詞條 {n}", { n: i + 1 })]);
  });
  for (const [id, where] of others) {
    if (id === e.id) return t("已在{where}", { where });
    const o = S.idx.get(id);
    if (e.compatibilityId !== -1 && o.compatibilityId === e.compatibilityId) return t("與{where}互斥", { where });
  }
  return "";
}

// ------------------------------------------------------------------ combo box
// showHeroFilter: Nightfarer filter (S.hero, kept across pickers) next to the pool filter & category sidebar
function combo({ value, placeholder, options, onPick, showPoolFilter = false, showHeroFilter = false }) {
  const box = el("div", { class: "combo" });
  let open = false, active = 0, poolFilter = "all", catFilter = "", weaponsOpen = false;
  let input, list, countEl, resetBtn, heroSel = null, onOutside = null;
  let catEntries = []; // { key, btn, cntEl }
  let weaponHdrCnt = null;
  const cur = value !== null ? S.idx.get(value) : null;

  const closed = () => el("div", {
    class: "sel", tabindex: 0,
    onclick: openList,
    onkeydown: (ev) => {
      if (ev.key === "Enter" || ev.key === " " || ev.key === "ArrowDown") { ev.preventDefault(); openList(); }
    },
  },
  cur ? el("span", {}, nameOf(cur), el("span", { class: "sub" }, `  #${cur.id}`)) : el("span", { class: "ph" }, placeholder),
  cur ? el("button", { type: "button", class: "ghost clear-btn", title: t("清除"), onclick: (ev) => { ev.stopPropagation(); onPick(null); } }, "✕") : "▾");

  function openList() {
    if (open) return;
    open = true;
    poolFilter = "all";
    catFilter = "";
    weaponsOpen = false;
    catEntries = [];
    weaponHdrCnt = null;
    box.replaceChildren();

    input = el("input", { placeholder: t("搜尋名稱、英文、ID 或空白分隔多關鍵字…") });
    const searchClear = el("button", {
      type: "button", class: "ghost search-clear hidden", title: t("清除"),
      onclick: () => { input.value = ""; searchClear.classList.add("hidden"); active = 0; render(); input.focus(); },
    }, "✕");
    const searchWrap = el("div", { class: "search-wrap" }, input, searchClear);

    const chips = [];
    const ddBar = el("div", { class: "dd-bar" });
    const ddLeft = el("div", { class: "dd-left" });
    heroSel = null;
    if (showHeroFilter) {
      heroSel = el("select", {
        class: "cat-sel" + (S.hero ? " active" : ""), title: t("角色"),
        onchange: (ev) => {
          S.hero = ev.target.value;
          heroSel.classList.toggle("active", Boolean(S.hero));
          active = 0;
          render();
          input.focus();
        },
      }, el("option", { value: "" }, t("全部角色")),
      el("option", { value: "_common" }, t("通用詞條")),
      ...HEROES.map(([en]) => el("option", { value: en }, t("【{hero}】專屬", { hero: heroName(en) }))));
      heroSel.value = S.hero;
      ddLeft.append(el("span", { class: "dd-lbl" }, t("角色")), heroSel);
    }

    if (showPoolFilter) {
      const chipWrap = el("div", { class: "dd-chips" });
      for (const [key, label] of [["all", t("全部")], ["a", t("A池·需詛咒")], ["bc", t("B/C池")]]) {
        const chip = el("button", {
          type: "button",
          class: "chip" + (key === "a" ? " a" : "") + (key === "all" ? " on" : ""),
          onclick: () => {
            poolFilter = key;
            chips.forEach(([k, b]) => b.classList.toggle("on", k === key));
            active = 0;
            render();
            input.focus();
          },
        }, label);
        chips.push([key, chip]);
        chipWrap.append(chip);
      }
      ddLeft.append(el("span", { class: "dd-lbl" }, t("詞條池")), chipWrap);
    }

    resetBtn = el("button", {
      type: "button", class: "dd-reset hidden",
      onclick: () => {
        input.value = "";
        searchClear.classList.add("hidden");
        if (showHeroFilter) {
          S.hero = "";
          if (heroSel) { heroSel.value = ""; heroSel.classList.remove("active"); }
        }
        poolFilter = "all";
        chips.forEach(([k, b]) => b.classList.toggle("on", k === "all"));
        catFilter = "";
        active = 0;
        render();
        input.focus();
      },
    }, t("重設篩選"));
    countEl = el("span", { class: "dd-count" });
    const ddRight = el("div", { class: "dd-right" }, resetBtn, countEl);
    ddBar.append(ddLeft, ddRight);

    // category sidebar: only categories that have an effect in this picker; counts follow the other filters
    const catsPane = el("div", { class: "dd-cats" });
    const addCatBtn = (key, label) => {
      const cntEl = el("span", { class: "dd-cat-cnt" }, "0");
      const btn = el("button", {
        type: "button",
        class: "dd-cat-btn" + (key === catFilter ? " on" : ""),
        onclick: () => { catFilter = key; active = 0; render(); input.focus(); },
      }, el("span", { class: "dd-cat-lbl" }, label), cntEl);
      catEntries.push({ key, btn, cntEl });
      return btn;
    };
    catsPane.append(addCatBtn("", t("全部分類")));

    const all = options();
    const present = new Set(all.flatMap(({ e }) => e.categories || []));
    for (const [group, items] of S.categoryGroups) {
      const visible = items.filter(([key]) => present.has(key));
      if (!visible.length) continue;
      const isWeapons = visible.every(([k]) => k.startsWith("weapon:"));
      if (isWeapons) {
        const chevron = el("span", { class: "dd-chev" }, weaponsOpen ? "▾" : "▸");
        weaponHdrCnt = el("span", { class: "dd-cat-cnt" }, "0");
        const grpWrap = el("div", { class: "dd-cat-group" + (weaponsOpen ? "" : " hidden") });
        const hdr = el("button", {
          type: "button", class: "dd-cat-hdr collapsible",
          onclick: () => {
            weaponsOpen = !weaponsOpen;
            chevron.textContent = weaponsOpen ? "▾" : "▸";
            grpWrap.classList.toggle("hidden", !weaponsOpen);
            input.focus();
          },
        }, chevron, el("span", { class: "dd-cat-lbl" }, group), weaponHdrCnt);
        for (const [key, label] of visible) grpWrap.append(addCatBtn(key, label));
        catsPane.append(hdr, grpWrap);
      } else {
        catsPane.append(el("div", { class: "dd-cat-hdr" }, group));
        for (const [key, label] of visible) catsPane.append(addCatBtn(key, label));
      }
    }

    list = el("div", { class: "list" });
    const ddBody = el("div", { class: "dd-body" }, catsPane, list);
    const dropdown = el("div", { class: "dropdown" }, ddBar, ddBody);
    box.append(searchWrap, dropdown);

    input.addEventListener("input", () => {
      searchClear.classList.toggle("hidden", !input.value);
      active = 0;
      render();
    });
    input.addEventListener("keydown", (ev) => {
      const items = [...list.querySelectorAll(".opt:not(.dis)")];
      if (ev.key === "ArrowDown") { active = Math.min(active + 1, items.length - 1); mark(items); ev.preventDefault(); }
      else if (ev.key === "ArrowUp") { active = Math.max(active - 1, 0); mark(items); ev.preventDefault(); }
      else if (ev.key === "Enter") { if (items[active]) items[active].click(); }
      else if (ev.key === "Escape") close();
    });

    onOutside = (ev) => { if (!box.contains(ev.target)) close(); };
    document.addEventListener("pointerdown", onOutside, true);
    render();
    input.focus();
  }

  function mark(items) {
    items.forEach((x, i) => x.classList.toggle("active", i === active));
    if (items[active]) items[active].scrollIntoView({ block: "nearest" });
  }
  function close() {
    if (!open) return;
    open = false;
    if (onOutside) { document.removeEventListener("pointerdown", onOutside, true); onOutside = null; }
    box.replaceChildren(closed());
  }
  function render() {
    const tokens = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const base = options().filter(({ e }) => {
      if (poolFilter === "a" && !e.needsCurse) return false;
      if (poolFilter === "bc" && e.needsCurse) return false;
      return !showHeroFilter || heroMatch(e, S.hero);
    });
    for (const { key, btn, cntEl } of catEntries) {
      const n = key ? base.filter(({ e }) => (e.categories || []).includes(key)).length : base.length;
      cntEl.textContent = String(n);
      btn.classList.toggle("on", key === catFilter);
      btn.classList.toggle("zero", n === 0 && key !== catFilter);
    }
    if (weaponHdrCnt) {
      const wCnt = base.filter(({ e }) => (e.categories || []).some((k) => k.startsWith("weapon:"))).length;
      weaponHdrCnt.textContent = String(wCnt);
    }

    const hasActive = Boolean(tokens.length || (showHeroFilter && S.hero) || catFilter || poolFilter !== "all");
    resetBtn.classList.toggle("hidden", !hasActive);

    const rows = base.filter(({ e }) => {
      if (catFilter && !(e.categories || []).includes(catFilter)) return false;
      if (!tokens.length) return true;
      const hay = `${e.id} ${e.name_zh_tw || ""} ${e.name_en || ""} ${e.name_zh_cn || ""}`.toLowerCase();
      return tokens.every((tok) => hay.includes(tok));
    });
    countEl.textContent = t("共 {n} 條", { n: rows.length });
    list.replaceChildren(...rows.slice(0, 300).map(({ e, reason, tags }) => el("div", {
      class: "opt" + (reason ? " dis" : ""), title: reason || "",
      onclick: () => { if (!reason) { close(); onPick(e.id); } },
    },
    el("div", { class: "opt-head" },
      el("span", { class: "opt-name" }, nameOf(e)),
      tags.length ? el("span", { class: "opt-tags" }, ...tags) : null),
    el("div", { class: "sub" },
      `#${e.id}${otherName(e) ? "  " + otherName(e) : ""}`,
      reason ? el("span", { class: "tag a" }, reason) : null))));
    if (!rows.length) list.append(el("div", { class: "opt dis" }, t("沒有符合的詞條")));
    if (rows.length > 300) list.append(el("div", { class: "opt dis" }, t("還有 {n} 條，請輸入關鍵字縮小範圍", { n: rows.length - 300 })));
    mark([...list.querySelectorAll(".opt:not(.dis)")]);
  }
  box.append(closed());
  return box;
}

function effectTags(e) {
  const tags = [];
  if (S.mode === "deep") tags.push(e.needsCurse ? el("span", { class: "tag a" }, t("A池·需詛咒")) : el("span", { class: "tag" }, t("B/C池")));
  else if (!e.pools.includes("normal_102")) tags.push(el("span", { class: "tag new", title: t("1.03／DLC 新詞條：1.02 舊池商店抽不到；未擁有 DLC 時出擊獎勵抽不到") }, "1.03"));
  const h = heroTag(e);
  if (h) tags.push(el("span", { class: "tag hero" }, h));
  return tags;
}

function slotOptions(i) {
  return () => positivePool()
    .map((e) => ({ e, reason: conflictReason(e, { kind: "slot", i }), tags: effectTags(e) }));
}
function curseOptions(i) {
  return () => cursePool().map((e) => ({ e, reason: conflictReason(e, { kind: "curse", i }), tags: [] }));
}

// ------------------------------------------------------------------ tabs & status
function switchTab(tabName) {
  document.querySelectorAll("#apply-tabs .tab").forEach((b) => {
    const active = b.dataset.tab === tabName;
    b.classList.toggle("on", active);
    b.setAttribute("aria-selected", active ? "true" : "false");
  });
  document.querySelectorAll("#apply-panel .tab-pane").forEach((p) => {
    p.classList.toggle("hidden", p.dataset.pane !== tabName);
  });
}

function updateBaseBadge() {
  const badge = $("#base-badge");
  badge.className = "badge " + (S.baseLoaded ? "ok" : "warn");
  badge.textContent = S.baseLoaded ? t("已載入") : t("未載入");
}

// ------------------------------------------------------------------ presets
function modePresets() {
  return (S.presets || []).filter((p) => p.mode === S.mode);
}

function renderPresets() {
  const sel = $("#preset-select");
  const list = modePresets();
  sel.replaceChildren(
    el("option", { value: "" }, list.length ? t("選擇常用配裝…") : t("尚無常用配裝")),
    ...list.map((p) => el("option", { value: p.name }, p.name))
  );
  $("#btn-preset-del").disabled = true;
}

async function savePreset() {
  if (!S.slots.some((x) => x !== null) && !S.curses.some((x) => x !== null)) {
    msg(t("請先選擇至少 1 個詞條再儲存配裝"), "warn");
    return;
  }
  const name = await showModal({
    title: t("儲存常用配裝"),
    message: t("配裝名稱："),
    inputDefault: "",
    okText: t("儲存"),
  });
  if (!name) return;
  const trimmed = name.trim().slice(0, 60);
  if (!trimmed) return;
  const entry = { name: trimmed, mode: S.mode, slots: [...S.slots], curses: [...S.curses] };
  const next = [entry, ...(S.presets || []).filter((p) => !(p.mode === S.mode && p.name === trimmed))];
  try {
    const r = await api("/api/settings", { presets: next });
    S.presets = (r.settings && r.settings.presets) || next;
    renderPresets();
    $("#preset-select").value = trimmed;
    $("#btn-preset-del").disabled = false;
    msg(t("已儲存配裝：{name}", { name: trimmed }));
  } catch (e) { msg("✗ " + e.message, "err"); }
}

async function deletePreset() {
  const name = $("#preset-select").value;
  if (!name) return;
  const next = (S.presets || []).filter((p) => !(p.mode === S.mode && p.name === name));
  try {
    const r = await api("/api/settings", { presets: next });
    S.presets = (r.settings && r.settings.presets) || next;
    renderPresets();
    msg(t("已刪除配裝：{name}", { name }), "ok");
  } catch (e) { msg("✗ " + e.message, "err"); }
}

// ------------------------------------------------------------------ render
function renderSlots() {
  const wrap = $("#slots");
  wrap.replaceChildren();
  for (let i = 0; i < 3; i++) {
    const id = S.slots[i];
    const e = id !== null ? S.idx.get(id) : null;
    const title = S.mode === "normal" ? `e${i + 1}` : t("詞條 {n}", { n: i + 1 });
    const slot = el("div", { class: "slot" },
      el("div", { class: "slot-head" },
        el("span", { class: "slot-title" }, title, el("small", {}, slotInfo(S.mode, i))),
        el("span", { class: "slot-tools" },
          el("button", { title: t("往上移（提高優先順序）"), disabled: i === 0, onclick: () => swap(i, i - 1) }, "↑"),
          el("button", { title: t("往下移（降低優先順序）"), disabled: i === 2, onclick: () => swap(i, i + 1) }, "↓"))),
      combo({
        value: id, placeholder: t("選擇{title}", { title }), options: slotOptions(i),
        showPoolFilter: S.mode === "deep", showHeroFilter: true,
        onPick: (v) => { S.slots[i] = v; if (v !== null && !S.idx.get(v).needsCurse) S.curses[i] = null; changed(); },
      }));
    // empty slots only offer a curse once something is chosen (keeps the empty deep form uncluttered)
    if (curseAllowed(i) && (e || S.curses[i] !== null || S.slots.some((x) => x !== null))) {
      slot.append(el("div", { class: "curse-row" },
        el("div", { class: "lbl" }, e ? t("此詞條必定附帶 1 條負面詞條（可指定，留空＝隨機）")
          : t("空槽也可只指定負面詞條：它會配在遊戲隨機抽到的 A 池詞條上（可留空）")),
        combo({ value: S.curses[i], placeholder: t("選擇負面詞條（可留空）"), options: curseOptions(i), onPick: (v) => { S.curses[i] = v; changed(); } })));
    }
    wrap.append(slot);
  }
  $("#slot-hint").textContent = S.mode === "normal"
    ? t("一般遺物：e1 放最想要的詞條。寫入後 細膩＝e1、端正＝e1＋e2、遼闊＝e1＋e2＋e3（100%）。只選 1～2 條時，其餘槽位隨機但不會與所選詞條衝突。")
    : t("深夜遺物：模板（AAA／AB…）由遊戲決定，只能做到高機率。A 池詞條必定附帶負面詞條；B／C 池詞條不帶。空槽可以只指定負面詞條（配在隨機 A 池詞條上）。");
}

function swap(a, b) {
  [S.slots[a], S.slots[b]] = [S.slots[b], S.slots[a]];
  [S.curses[a], S.curses[b]] = [S.curses[b], S.curses[a]];
  changed();
}

function renderGroups() {
  const box = $("#groups");
  box.replaceChildren();
  const list = S.mode === "normal" ? S.normalGroups : S.deepGroups;
  for (const g of list) {
    const st = S.check && S.check.groups ? S.check.groups[g] : null;
    box.append(el("label", {},
      el("input", { type: "checkbox", checked: S.groups[g], onchange: (ev) => { S.groups[g] = ev.target.checked; staleSim(); changed(); } }),
      el("span", {}, S.groupLabels[g],
        st ? el("span", { class: "st " + (st.ok ? "ok" : "bad") }, st.ok ? "  ✓ " + t("可套用") : `  ✗ ${st.msg}`) : "")));
  }
}

function renderCheck() {
  const c = S.check;
  const v = $("#verdict");
  const checks = $("#checks"), order = $("#order");
  checks.replaceChildren(); order.replaceChildren();
  if (!c) {
    v.className = "badge"; v.textContent = t("未選擇");
    order.append(el("div", { class: "empty-card" }, t("選擇詞條後可預覽遊戲內的排列順序")));
    renderGroups();
    updateButtons();
    return;
  }
  v.className = "badge " + (c.ok ? "ok" : "bad");
  v.textContent = c.ok ? "✓ " + t("合法") : "✗ " + t("不合法");
  for (const x of c.checks) {
    checks.append(el("li", { class: x.ok ? "ok" : "bad" }, el("span", { class: "mark" }, x.ok ? "✓" : "✗"),
      el("span", { class: "rule" }, x.rule), el("span", {}, x.msg)));
  }
  for (const id of c.order) {
    const e = S.idx.get(id);
    order.append(el("div", { class: "relic-row" },
      el("span", { class: "relic-dot" }, "◆"),
      el("span", {}, nameOf(e)),
      el("span", { class: "sid" }, `#${id} · sortId ${e.sortId}`)));
  }
  if (S.mode === "deep") {
    S.curses.forEach((cid, i) => {
      if (cid !== null && curseAllowed(i)) {
        const ce = S.idx.get(cid);
        order.append(el("div", { class: "relic-row relic-curse" },
          el("span", {}, `▾ ${t("詛咒：")}${nameOf(ce)}`),
          el("span", { class: "sid" }, `#${cid}`)));
      }
    });
  }
  renderGroups();
  updateButtons();
}

function updateButtons() {
  const ok = S.check && S.check.ok;
  const tip = S.baseLoaded ? "" : t("需先載入原版 regulation.bin");
  for (const b of ["#btn-sim", "#btn-export", "#btn-live"]) {
    $(b).disabled = !ok;
    $(b).title = tip;
  }
  if (!S.liveSupported) {
    $("#btn-live").disabled = true; $("#btn-live-restore").disabled = true; $("#btn-live-status").disabled = true;
    $("#live-hint").textContent = t("即時寫入只能在 Windows 上使用（目前平台：{platform}）。遊戲需以關閉 EAC 的方式啟動（例如 me3）。", { platform: S.platform });
    $("#btn-live").title = $("#live-hint").textContent;
  } else {
    $("#live-hint").textContent = t("即時寫入：遊戲需以關閉 EAC 的方式啟動（例如 me3）並進入圓桌廳堂；重開遊戲即恢復原狀。若權限不足，請以系統管理員身分執行。");
  }
}

// ------------------------------------------------------------------ messages / sim
function msg(text, kind = "ok") {
  $("#messages").prepend(el("div", { class: "msg " + kind }, text));
  const all = $("#messages").children;
  while (all.length > 8) all[all.length - 1].remove();
}
function showWarnings(ws) { (ws || []).forEach((w) => msg("⚠ " + w, "warn")); }
function staleSim() {
  if (S.lastSim) {
    S.simStale = true;
    $("#sim-stale").classList.remove("hidden");
    $("#sim").style.opacity = 0.55;
  }
}

function probBar(pct, cls = "") {
  const w = Math.max(0, Math.min(100, Math.round(pct * 100)));
  return el("div", { class: "prob-bar" }, el("div", { class: "prob-fill" + (cls ? " " + cls : ""), style: `width:${w}%` }));
}

function renderSim(res) {
  S.lastSim = res;
  S.simStale = false;
  $("#sim-stale").classList.add("hidden");
  const box = $("#sim");
  box.style.opacity = 1;
  box.replaceChildren();
  const label = (ids) => ids.map((id) => nameOf(S.idx.get(id))).join(t("　＋　"));
  for (const f of res.sim) {
    const tb = el("table");
    for (const s of f.shapes) {
      const cells = [];
      if (s.empty > 0) cells.push(el("div", { class: "empty" }, `${t("空槽（非法遺物）")} ${(s.empty * 100).toFixed(0)}%`));
      if (s.best > 0) cells.push(el("div", { class: "hit-row" },
        el("span", { class: "hit" }, t("含 {n} 條所選詞條：{pct}%", { n: s.best, pct: (s.hit * 100).toFixed(0) })),
        probBar(s.hit, "ok")));
      for (const o of s.outcomes) {
        const pctTxt = `${(o.pct * 100).toFixed(o.pct < 0.1 ? 1 : 0)}%`;
        cells.push(el("div", { class: "out-row" },
          el("span", {}, label(o.effects),
            o.curses.length ? el("span", { class: "cur" }, `　｜${t("詛咒：")}${label(o.curses)}`) : ""),
          el("span", { class: "out-right" }, probBar(o.pct), el("span", { class: "pct-txt" }, pctTxt))));
      }
      if (s.more) cells.push(el("div", { class: "sub" }, t("…另有 {n} 種結果", { n: s.more })));
      tb.append(el("tr", {}, el("td", { class: "shape" }, s.shape), el("td", {}, cells)));
    }
    box.append(el("div", { class: "simfam" }, el("h4", {}, f.label, f.note ? el("span", { class: "sub" }, `　（${f.note}）`) : ""), tb));
  }
}

function request() {
  const { effects, curses } = chosenIds();
  return { effects, curses, mode: S.mode, dlc: S.dlc,
    groups: Object.keys(S.groups).filter((g) => S.groups[g]) };
}

async function run(btn, fn) {
  const b = $(btn), old = b.textContent;
  b.disabled = true; b.textContent = t("處理中…");
  try { await fn(); } catch (e) { msg("✗ " + e.message, "err"); }
  finally { b.textContent = old; b.disabled = false; updateButtons(); }
}

// ------------------------------------------------------------------ save audit (read-only)
const RELIC_COLORS = { 0: "#d0574a", 1: "#5a8fd8", 2: "#d8b84a", 3: "#5fb36a" };

function renderSaveFiles(files) {
  $("#save-files").replaceChildren(...files.map((f) => el("option", { value: f })));
  if (!$("#save-path").value && files.length) $("#save-path").value = files[0];
}

function renderAudit() {
  const res = S.audit;
  if (!res) return;
  const onlyBad = $("#audit-bad-only").checked;
  const box = $("#audit");
  const out = [el("p", {}, t("存檔："), el("code", {}, res.path))];
  if (!res.slots.length) out.push(el("p", { class: "warn" }, t("存檔中沒有角色欄位")));
  const curseDiv = (c) => el("div", { class: "cur" }, `　└ ${c.name} `, el("span", { class: "sub" }, String(c.id)));
  for (const s of res.slots) {
    const cls = s.bad ? "bad" : s.warn ? "warn" : "ok";
    out.push(el("h4", {}, t("欄位 {n}：{name}", { n: s.index + 1, name: s.name }), "　",
      el("span", { class: cls }, t("{total} 件遺物，不合法 {bad} 件、需注意 {warn} 件", s))));
    if (!s.checksumOk) out.push(el("div", { class: "warn" }, "⚠ " + t("此欄位的 MD5 校驗不符（存檔可能損壞或被修改過）")));
    if (s.note) out.push(el("div", { class: "warn" }, "⚠ " + t("找不到背包清單，已列出所有遺物紀錄（可能包含已賣掉的遺物）")));
    const rows = s.relics.filter((r) => r.status !== "ok" || !onlyBad);
    if (!rows.length) {
      out.push(!s.bad && !s.warn ? el("div", { class: "ok" }, "✓ " + t("沒有發現不合法的遺物"))
        : el("div", { class: "hint" }, t("（沒有符合條件的遺物）")));
      continue;
    }
    const tb = el("table", { class: "audit-table" });
    for (const r of rows) {
      const mark = { ok: ["ok", "✓"], warn: ["warn", "⚠"], bad: ["bad", "✗"] }[r.status];
      const effs = [];
      r.effects.forEach((e, i) => {
        effs.push(el("div", {}, `${e.name} `, el("span", { class: "sub" }, String(e.id))));
        if (r.curses[i]) effs.push(curseDiv(r.curses[i]));
      });
      r.curses.slice(r.effects.length).forEach((c) => { if (c) effs.push(curseDiv(c)); });
      tb.append(el("tr", {},
        el("td", { class: mark[0] }, mark[1]),
        el("td", {}, el("span", { style: `color:${RELIC_COLORS[r.color] || "#8d8a82"}` }, "● "), `${r.name} `,
          el("span", { class: "sub" }, String(r.id)), r.deep ? el("span", { class: "tag-deep" }, " " + t("深夜")) : "", r.favorite ? " ★" : ""),
        el("td", {}, effs.length ? effs : "—"),
        el("td", {}, r.issues.map((i) => el("div", { class: i.level === "error" ? "bad" : "warn" }, (i.level === "error" ? "✗ " : "⚠ ") + i.msg)))));
    }
    out.push(tb);
    if (s.leftovers) out.push(el("div", { class: "hint" }, t("另有 {n} 筆已不在背包中的遺物紀錄（賣掉或分解後殘留），已略過", { n: s.leftovers })));
  }
  box.replaceChildren(...out);
}

function setMode(mode) {
  if (S.mode === mode) return;
  S.mode = mode;
  document.querySelectorAll("#mode-seg button").forEach((x) => x.classList.toggle("on", x.dataset.mode === mode));
  S.slots = [null, null, null]; S.curses = [null, null, null]; S.check = null; S.lastSim = null; S.simStale = false;
  $("#sim-stale").classList.add("hidden");
  $("#sim").replaceChildren(el("p", { class: "hint" }, t("按「模擬結果」查看每種遺物會抽出什麼。")));
  renderPresets();
  changed(); renderCheck();
}

async function runAudit() {
  S.audit = await api("/api/save/audit", { path: $("#save-path").value });
  afterAudit();
}

// a save chosen in the browser: sent to the local server as base64, read there and never stored
async function auditFile(file) {
  const data = await new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(String(fr.result).replace(/^data:[^,]*,/, ""));
    fr.onerror = () => reject(fr.error || new Error(file.name));
    fr.readAsDataURL(file);
  });
  S.audit = await api("/api/save/audit-file", { name: file.name, data });
  afterAudit();
}

function afterAudit() {
  renderAudit();
  renderLibrary();
  msg(t("存檔檢查：{total} 件遺物，不合法 {bad} 件、需注意 {warn} 件", S.audit), S.audit.bad ? "err" : S.audit.warn ? "warn" : "ok");
}

// ------------------------------------------------------------------ backup
function renderBackup(b) {
  if (!b) return;
  const info = $("#backup-info");
  const lines = [];
  lines.push(b.gameRegulation
    ? el("div", { class: "ok" }, "✓ " + t("遊戲 regulation.bin："), el("code", {}, b.gameRegulation))
    : el("div", { class: "bad" }, "✗ " + t("找不到遊戲的 regulation.bin（請在「寫入」頁填入路徑）")));
  if (b.saveDirs.length) {
    for (const s of b.saveDirs) {
      const acc = s.accounts.map((a) => `${a.steamId}（${a.files.filter((f) => /\.(sl2|co2)$/.test(f)).join(t("、"))}）`).join(t("；"));
      lines.push(el("div", { class: "ok" }, "✓ " + t("遊戲存檔："), el("code", {}, s.dir), acc ? `　${t("帳號")} ${acc}` : ""));
    }
  } else {
    lines.push(el("div", { class: "bad" }, "✗ " + t("找不到遊戲存檔（%APPDATA%\\Nightreign）")));
  }
  lines.push(el("div", {}, t("備份位置："), el("code", {}, b.backupDir)));
  if (b.sessionBackup) lines.push(el("div", { class: "ok" }, t("本次已備份：") + b.sessionBackup.name));
  info.replaceChildren(...lines);
  $("#auto-backup").checked = b.autoBackup !== false;
  const list = $("#backup-list");
  list.replaceChildren(...b.backups.map((x) => el("li", {},
    el("b", {}, x.name), t("　{reason}・{n} 個檔案・{mb} MB", { reason: x.reason === "manual" ? t("手動") : t("寫入前自動"), n: x.files, mb: (x.bytes / 1e6).toFixed(1) }),
    x.errors.length ? el("span", { class: "empty" }, t("・{n} 個失敗", { n: x.errors.length })) : "")));
  if (!b.backups.length) list.append(el("li", {}, t("尚無備份")));
}
const refreshBackup = async () => renderBackup(await api("/api/backup/status", {}));

// ------------------------------------------------------------------ state changes
let checkTimer = null, checkSeq = 0;
function changed() {
  renderSlots();
  staleSim();
  clearTimeout(checkTimer);
  const seq = ++checkSeq;
  checkTimer = setTimeout(async () => {
    const { effects } = chosenIds();
    if (!effects.length) { S.check = null; renderCheck(); updateButtons(); return; }
    let res;
    try { res = await api("/api/check", request()); }
    catch (e) { res = { ok: false, checks: [{ rule: t("錯誤"), ok: false, msg: e.message }], order: [], groups: {} }; }
    if (seq !== checkSeq) return;
    S.check = res;
    renderCheck();
  }, 120);
}

function randomCombo() {
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  let pool = positivePool();
  if (S.mode === "normal" && !S.dlc) pool = pool.filter((e) => e.pools.includes("normal_102"));
  else if (S.mode === "deep" && !S.dlc) pool = pool.filter((e) => e.pools.includes("deepA") || e.pools.includes("deepB"));
  const byCompat = new Map();
  for (const e of pool) { const k = e.compatibilityId === -1 ? `id${e.id}` : e.compatibilityId; (byCompat.get(k) || byCompat.set(k, []).get(k)).push(e); }
  const groups = shuffle([...byCompat.values()]).slice(0, 3);
  if (!groups.length) return;
  const picks = groups.map((g) => g[Math.floor(Math.random() * g.length)].id);
  S.slots = [...picks, null, null, null].slice(0, 3);
  S.curses = [null, null, null];
  if (S.mode === "deep") {
    const usedCompat = new Set(picks.map((id) => S.idx.get(id).compatibilityId).filter((c) => c !== -1));
    const usedIds = new Set(picks);
    const curses = shuffle(cursePool().slice());
    picks.forEach((id, i) => {
      if (!S.idx.get(id).needsCurse) return;
      const c = curses.find((x) => !usedIds.has(x.id) && (x.compatibilityId === -1 || !usedCompat.has(x.compatibilityId)));
      if (c) {
        S.curses[i] = c.id;
        usedIds.add(c.id);
        if (c.compatibilityId !== -1) usedCompat.add(c.compatibilityId);
      }
    });
  }
  changed();
}

// ------------------------------------------------------------------ disclaimer
function setupDisclaimer(disc) {
  S.disc = disc;
  $("#disc-title").textContent = disc.title;
  $("#disc-text").textContent = disc.text;
  $("#disc-short").textContent = disc.short;
  const open = (require) => {
    $("#disc-accept").classList.toggle("hidden", !require);
    $("#disc-decline").classList.toggle("hidden", !require);
    $("#disc-close").classList.toggle("hidden", require);
    $("#disc-modal").classList.remove("hidden");
  };
  const close = () => $("#disc-modal").classList.add("hidden");
  $("#disc-link").onclick = (ev) => { ev.preventDefault(); open(false); };
  $("#disc-close").onclick = close;
  $("#disc-accept").onclick = async () => { await api("/api/disclaimer/accept", {}); S.disc.accepted = true; close(); };
  $("#disc-decline").onclick = () => {
    $("#disc-text").textContent = t("你沒有同意免責聲明，無法使用本工具。請關閉此頁面與伺服器視窗。");
    $("#disc-accept").classList.add("hidden"); $("#disc-decline").classList.add("hidden");
    document.querySelectorAll("main button, main input, main select").forEach((x) => { x.disabled = true; });
  };
  if (!disc.accepted) open(true);
}

// ------------------------------------------------------------------ language switch (in-place, preserves selections)
async function switchLanguage(code) {
  try {
    await api("/api/settings", { language: code });
    const d = await api("/api/init");
    S.lang = d.language;
    S.catalog = d.catalog || {};
    S.groupLabels = d.groups;
    S.categoryGroups = d.categoryGroups || [];
    S.baseLoaded = Boolean(d.baseLoaded);
    applyStaticTranslations();
    $("#base-info").textContent = d.baseInfo || t("尚未載入。即時寫入與匯出需要原版 regulation.bin（遊戲資料夾 Game\\regulation.bin）。");
    updateBaseBadge();
    renderPresets();
    renderBackup(d.backup);
    setupDisclaimer(d.disclaimer);
    renderSlots();
    if (S.audit) {
      try { S.audit = await api("/api/save/reaudit", {}); renderAudit(); }
      catch (e) { S.audit = null; $("#audit").replaceChildren(); }
    }
    S.vessels = d.vessels || S.vessels;           // labels are in the new language
    buildLibFilters();
    renderLibrary();
    if (chosenIds().effects.length) {
      S.check = await api("/api/check", request());
    }
    renderCheck();
    if (S.lastSim) {
      renderSim(S.lastSim);
      if (S.simStale) staleSim();
    } else {
      $("#sim").replaceChildren(el("p", { class: "hint" }, t("按「模擬結果」查看每種遺物會抽出什麼。")));
    }
  } catch (e) { msg("✗ " + e.message, "err"); }
}

// ------------------------------------------------------------------ relic library + relic combinations (side panel)
// Read-only towards the save. Combinations are stored by the server in combos.json (nrrelic/combos.py); a slot
// holds the relic's content (ID + effects + curses), matched against the save by `sig`.
const COLOR_NAMES = ["火燃", "水滴", "光耀", "幽靜", "任意顏色"];
const COLOR_HEX = { 0: "#d0574a", 1: "#5a8fd8", 2: "#d8b84a", 3: "#5fb36a", 4: "#d8d4c8" };
const COLOR_EMOJI = { 0: "🔴", 1: "🔵", 2: "🟡", 3: "🟢", 4: "⚪" };
const L = {
  open: false, slot: null, colors: new Set([0, 1, 2, 3]), sel: null, comboId: null, savedId: null, ev: null,
};
const colorName = (c) => (c >= 0 && c < COLOR_NAMES.length ? t(COLOR_NAMES[c]) : "?");
const kindLabel = (kind, i) => t(kind === "deep" ? "深夜槽 {n}" : "一般槽 {n}", { n: i + 1 });
const dot = (c) => el("span", { class: "dot", style: `background:${COLOR_HEX[c] || "#555"}` });
const pad3 = (a) => { const r = (a || []).slice(0, 3).map((x) => (x === null || x === undefined || x < 0 ? -1 : x)); while (r.length < 3) r.push(-1); return r; };
const slotSig = (s) => s ? `${s.relic}:${pad3(s.effects).join(",")}:${pad3(s.curses).join(",")}` : null;
const makeSlot = (r) => ({ relic: r.id, effects: pad3(r.rawEffects), curses: pad3(r.rawCurses) });
const relicInfo = (id) => S.relics[id] || S.relics[String(id)] || null;
function savePresets() {
  if (!S.audit || L.slot === null) return [];
  const s = S.audit.slots.find((x) => x.index === L.slot);
  return (s && s.presets) || [];
}
const allCombos = () => S.combos.concat(savePresets());
const currentCombo = () => S.combos.find((c) => c.id === L.comboId) || null;
const savedCurrent = () => savePresets().find((c) => c.id === L.savedId) || null;
const comboTitle = (c) => !c.readonly ? c.name : t("［遊戲］{name}", { name: c.name }) + (c.equipped ? t("（裝備中）") : "");
const ingameHandles = () => new Set(savePresets().flatMap((c) => c.handles.filter(Boolean)));

function comboUses(sig) {
  const out = [];
  for (const c of allCombos()) for (const k of ["normal", "deep"]) c[k].forEach((s, i) => { if (s && slotSig(s) === sig) out.push([c, k, i]); });
  return out;
}
function slotFits(vessel, kind, i, rel) {
  if (!rel || Boolean(rel.isDeep) !== (kind === "deep")) return false;
  if (!vessel) return true;
  const color = vessel[kind === "deep" ? "deepSlots" : "slots"][i];
  return color === 4 || color === rel.color;
}
const vesselOf = (c) => (c && c.vessel !== null ? S.vessels.find((v) => v.id === c.vessel) : null) || null;

function setLibOpen(on, save = true) {
  L.open = on;
  $("#lib-panel").classList.toggle("hidden", !on);
  $("#shell").classList.toggle("lib-open", on);
  document.body.classList.toggle("lib-open", on);
  $("#btn-lib").classList.toggle("on", on);
  if (save) api("/api/settings", { sidebarOpen: on }).catch(() => {});
}

function switchLibTab(name) {
  document.querySelectorAll("#lib-tabs .tab").forEach((b) => {
    b.classList.toggle("on", b.dataset.tab === name);
    b.setAttribute("aria-selected", b.dataset.tab === name ? "true" : "false");
  });
  document.querySelectorAll("#lib-panel .lib-pane").forEach((p) => p.classList.toggle("hidden", p.dataset.pane !== name));
}

function popupMenu(anchor, items) {
  const m = $("#popup-menu");
  m.replaceChildren(...items.map((it) => it === "-" ? el("hr")
    : el("button", { disabled: it.disabled, onclick: () => { hide(); it.fn(); } }, it.label)));
  const r = anchor.getBoundingClientRect();
  m.style.left = `${r.left + window.scrollX}px`;
  m.style.top = `${r.bottom + window.scrollY + 4}px`;
  m.classList.remove("hidden");
  function hide() { m.classList.add("hidden"); document.removeEventListener("mousedown", outside, true); }
  function outside(ev) { if (!m.contains(ev.target)) hide(); }
  setTimeout(() => document.addEventListener("mousedown", outside, true), 0);
}

// ---- filters (rebuilt on language change)
function buildLibFilters() {
  const keep = { kind: $("#lib-kind").value, status: $("#lib-status").value, cat: $("#lib-cat").value, hero: $("#lib-hero").value };
  $("#lib-kind").replaceChildren(...[["", t("全部遺物")], ["normal", t("一般遺物")], ["deep", t("深夜遺物")]]
    .map(([k, l]) => el("option", { value: k }, l)));
  $("#lib-status").replaceChildren(...[["", t("全部狀態")], ["fav", t("★ 最愛")], ["unique", t("唯一遺物")],
    ["bad", t("有問題（不合法／需注意）")], ["unused", t("未用於任何組合")], ["used", t("已用於組合")],
    ["ingame", t("遊戲中裝備或預設組合使用")]]
    .map(([k, l]) => el("option", { value: k }, l)));
  const cat = [el("option", { value: "" }, t("全部詞條分類"))];
  for (const [group, items] of S.categoryGroups) {
    cat.push(el("optgroup", { label: group }, ...items.map(([k, l]) => el("option", { value: k }, l))));
  }
  $("#lib-cat").replaceChildren(...cat);
  $("#lib-hero").replaceChildren(el("option", { value: "" }, t("全部角色")),
    ...HEROES.map(([en]) => el("option", { value: en }, t("【{hero}】可用", { hero: heroName(en) }))));
  $("#lib-colors").replaceChildren(...[0, 1, 2, 3].map((c) => el("button", {
    class: L.colors.has(c) ? "" : "off", title: colorName(c), "aria-pressed": L.colors.has(c) ? "true" : "false",
    onclick: () => { L.colors.has(c) ? L.colors.delete(c) : L.colors.add(c); buildLibFilters(); renderLibList(); },
  }, COLOR_EMOJI[c])));
  for (const [id, v] of [["#lib-kind", keep.kind], ["#lib-status", keep.status], ["#lib-cat", keep.cat], ["#lib-hero", keep.hero]]) {
    if (v) $(id).value = v;
  }
  $("#combo-hero").replaceChildren(el("option", { value: "" }, t("（未指定角色）")),
    ...HEROES.map(([en]) => el("option", { value: en }, heroName(en))));
}

function libRows() {
  if (!S.audit || L.slot === null) return [];
  const s = S.audit.slots.find((x) => x.index === L.slot);
  return s ? s.relics : [];
}

function renderLibChars() {
  const sel = $("#lib-char");
  if (!S.audit || !S.audit.slots.length) {
    sel.replaceChildren(el("option", { value: "" }, S.audit ? t("存檔中沒有角色欄位") : t("（尚未讀取存檔）")));
    L.slot = null;
    return;
  }
  sel.replaceChildren(...S.audit.slots.map((s) => el("option", { value: String(s.index) },
    t("欄位 {n}：{name}（{total} 件）", { n: s.index + 1, name: s.name, total: s.total }))));
  if (L.slot === null || !S.audit.slots.some((s) => s.index === L.slot)) L.slot = S.audit.slots[0].index;
  sel.value = String(L.slot);
}

function relicMatch(r, words) {
  const kind = $("#lib-kind").value;
  if (kind && r.deep !== (kind === "deep")) return false;
  if (r.color >= 0 && r.color < 4 && !L.colors.has(r.color)) return false;
  const ids = r.effects.map((e) => e.id).concat(r.curses.filter(Boolean).map((c) => c.id));
  const effs = ids.map((i) => S.idx.get(i)).filter(Boolean);
  const cat = $("#lib-cat").value;
  if (cat && !effs.some((e) => (e.categories || []).includes(cat))) return false;
  const hero = $("#lib-hero").value;
  if (hero && effs.some((e) => e.heroes.length > 0 && e.heroes.length < 10 && !e.heroes.includes(hero))) return false;
  const st = $("#lib-status").value;
  if ((st === "fav" && !r.favorite) || (st === "unique" && !r.unique) || (st === "bad" && r.status === "ok")) return false;
  if ((st === "used" || st === "unused") && (comboUses(r.sig).length > 0) !== (st === "used")) return false;
  if (st === "ingame" && !ingameHandles().has(r.handle)) return false;
  if (words.length) {
    const hay = [r.name, r.id, ...r.effects.map((e) => e.name), ...r.curses.filter(Boolean).map((c) => c.name), ...ids].join(" ").toLowerCase();
    return words.every((w) => hay.includes(w));
  }
  return true;
}

function relicItem(r, onclick, selected) {
  const mark = { ok: "", warn: " ⚠", bad: " ✗" }[r.status];
  const li = el("li", { class: `st-${r.status}${selected ? " sel" : ""}`, onclick },
    el("div", {}, dot(r.color), " ", el("span", { class: "nm" }, r.name + mark), r.favorite ? " ★" : "",
      r.deep ? el("span", { class: "tag-deep" }, " " + t("深夜")) : ""));
  r.effects.forEach((e, i) => {
    li.append(el("div", { class: "ef" }, "・" + e.name));
    if (r.curses[i]) li.append(el("div", { class: "cu" }, "└ " + r.curses[i].name));
  });
  return li;
}

function renderLibList() {
  const rows = libRows();
  const words = $("#lib-search").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const shown = rows.filter((r) => relicMatch(r, words));
  if (!shown.some((r) => r.handle === L.sel)) L.sel = shown.length ? shown[0].handle : null;
  $("#lib-list").replaceChildren(...shown.map((r) => relicItem(r, () => { L.sel = r.handle; renderLibList(); }, r.handle === L.sel)));
  const filtered = shown.length !== rows.length;
  $("#lib-count").textContent = filtered ? `${shown.length}/${rows.length}` : String(rows.length);
  $("#lib-reset").classList.toggle("hidden", !filtered && !words.length);
  renderLibDetail();
}

function selectedRelic() { return libRows().find((r) => r.handle === L.sel) || null; }

function renderLibDetail() {
  const r = selectedRelic(), box = $("#lib-detail");
  $("#btn-lib-add").disabled = !r;
  $("#btn-lib-picker").disabled = !r || r.unique;
  if (!r) {
    box.replaceChildren(el("span", { class: "hint" }, S.audit ? t("（沒有符合條件的遺物）") : t("在「存檔檢查」分頁選擇存檔後，按「讀取存檔」列出遺物。")));
    return;
  }
  const tags = [colorName(r.color), r.deep ? t("深夜遺物") : t("一般遺物"), t("{n} 條詞條", { n: r.size })];
  if (r.unique) tags.push(t("唯一遺物"));
  if (r.favorite) tags.push("★");
  const used = comboUses(r.sig);
  const out = [
    el("div", {}, dot(r.color), " ", el("b", { style: `color:${COLOR_HEX[r.color] || "#8d8a82"}` }, r.name), " ", el("span", { class: "sub" }, String(r.id))),
    el("div", { class: "hint" }, tags.join(t("、"))),
    used.length
      ? el("div", { style: "margin:4px 0" }, t("用於組合："), ...used.flatMap(([c, k, i], n) => [n ? t("、") : "",
        el("a", { href: "#", class: c.readonly ? "ingame" : "", onclick: (ev) => { ev.preventDefault(); openCombo(c); } }, comboTitle(c)),
        el("span", { class: "hint" }, t("（{slot}）", { slot: kindLabel(k, i) }))]))
      : el("div", { class: "hint", style: "margin:4px 0" }, t("尚未用於任何組合")),
    ...r.issues.map((x) => el("div", { class: x.level === "error" ? "bad" : "warn" }, (x.level === "error" ? "✗ " : "⚠ ") + x.msg)),
  ];
  r.effects.forEach((e, i) => {
    out.push(el("div", {}, "・" + e.name));
    if (r.curses[i]) out.push(el("div", { class: "cur" }, "　└ " + r.curses[i].name));
  });
  box.replaceChildren(...out);
}

function loadRelicIntoPicker(relicId, effects, curses) {
  const rel = relicInfo(relicId);
  if (!rel) return;
  if (rel.group === "unique") { msg(t("唯一遺物的詞條是固定的，無法抽選"), "warn"); return; }
  setMode(rel.isDeep ? "deep" : "normal");
  const effs = pad3(effects).filter((e) => e !== -1 && S.idx.has(e));
  S.slots = [0, 1, 2].map((i) => (i < effs.length ? effs[i] : null));
  S.curses = S.mode === "deep" ? pad3(curses).map((c) => (c !== -1 && S.idx.has(c) ? c : null)) : [null, null, null];
  changed();
  msg(t("已把「{name}」的詞條放進抽選器", { name: (S.audit && libRows().find((r) => r.id === relicId) || {}).name || relicId }), "ok");
}

// ---- combinations
async function storeCombo(c) {
  const r = await api("/api/combos/save", { combo: c });
  S.combos = r.combos;
  L.comboId = r.combo.id;
  renderCombos();
  renderLibList();
  return r.combo;
}

async function newCombo(name) {
  if (name === undefined) {
    name = await showModal({ title: t("新增遺物組合"), message: t("組合名稱："), inputDefault: "", okText: t("確定") });
  }
  if (!name || !name.trim()) return null;
  const c = { name: name.trim().slice(0, 60), hero: $("#lib-hero").value || "", vessel: null, note: "",
    normal: [null, null, null], deep: [null, null, null] };
  const saved = await storeCombo(c);
  switchLibTab("combos");
  return saved;
}

async function addRelicToCombo(r, cid, anchor) {
  const rel = relicInfo(r.id);
  if (!rel) return;
  let c = cid ? S.combos.find((x) => x.id === cid) : await newCombo();
  if (!c) return;
  c = { ...c, normal: [...c.normal], deep: [...c.deep] };
  const kind = rel.isDeep ? "deep" : "normal", v = vesselOf(c);
  let idx = [0, 1, 2].find((i) => c[kind][i] === null && slotFits(v, kind, i, rel));
  if (idx === undefined) {
    const fits = [0, 1, 2].filter((i) => slotFits(v, kind, i, rel));
    if (!fits.length) {
      msg(t("「{name}」的容器沒有{color}的{kind}，無法放入", { name: c.name, color: colorName(rel.color), kind: rel.isDeep ? t("深夜槽") : t("一般槽") }), "warn");
      return;
    }
    idx = await new Promise((resolve) => {
      popupMenu(anchor || $("#btn-lib-add"), fits.map((i) => ({ label: t("取代 {slot}", { slot: kindLabel(kind, i) }), fn: () => resolve(i) })));
    });
  }
  c[kind][idx] = makeSlot(r);
  await storeCombo(c);
  msg(t("已把「{relic}」放入「{name}」的{slot}", { relic: r.name, name: c.name, slot: kindLabel(kind, idx) }));
}

function renderCombos() {
  const sel = $("#combo-select");
  if (!S.combos.some((c) => c.id === L.comboId)) L.comboId = S.combos.length ? S.combos[0].id : null;
  sel.replaceChildren(...S.combos.map((c) => el("option", { value: c.id }, c.name)));
  if (L.comboId) sel.value = L.comboId;
  $("#combo-editor").classList.toggle("hidden", !S.combos.length);
  $("#combo-empty").classList.toggle("hidden", S.combos.length > 0);
  const c = currentCombo();
  if (!c) return;
  $("#combo-hero").value = c.hero || "";
  $("#combo-vessel").replaceChildren(el("option", { value: "" }, t("（未選擇容器）")),
    ...S.vessels.filter((v) => !c.hero || !v.hero || v.hero === c.hero).map((v) => el("option", { value: String(v.id) },
      `${v.label}　${v.slots.map((x) => COLOR_EMOJI[x]).join("")}｜${v.deepSlots.map((x) => COLOR_EMOJI[x]).join("")}`)));
  $("#combo-vessel").value = c.vessel === null ? "" : String(c.vessel);
  $("#combo-note").value = c.note || "";
  evaluateCombo();
}

const evalSeq = { combo: 0, saved: 0 };
async function evaluateCombo(prefix = "combo") {
  const c = prefix === "saved" ? savedCurrent() : currentCombo();
  if (!c) return;
  const seq = ++evalSeq[prefix];
  try {
    const ev = await api("/api/combos/evaluate", { combo: c, slot: L.slot });
    if (seq !== evalSeq[prefix]) return;
    if (prefix === "combo") L.ev = ev; else L.savedEv = ev;
    renderComboEval(c, ev, prefix);
  } catch (e) { msg("✗ " + e.message, "err"); }
}

// prefix "combo" = the own-combination editor, "saved" = a read-only in-game combination
function renderComboEval(c, ev, prefix = "combo") {
  const ro = prefix === "saved";
  const lv = { error: ["bad", "✗"], warn: ["warn", "⚠"], info: ["hint", "ⓘ"] };
  const parts = [];
  if (c.unresolved) parts.push(el("div", { class: "warn" }, "⚠ " + t("有 {n} 件遺物在存檔中找不到（可能已賣掉），該格顯示為空", { n: c.unresolved })));
  if (ev.filled && (ev.owned || ev.missing)) {
    parts.push(el("div", { class: ev.missing ? "warn" : "ok" }, t("存檔中持有 {a}／{b} 件", { a: ev.owned, b: ev.filled })));
  }
  ev.issues.forEach((x) => parts.push(el("div", { class: lv[x.level][0] }, `${lv[x.level][1]} ${x.msg}`)));
  $(`#${prefix}-issues`).replaceChildren(...parts);
  for (const kind of ["normal", "deep"]) {
    $(`#${prefix}-${kind}`).replaceChildren(...ev.slots[kind].map((s, i) => {
      const empty = Boolean(s.empty);
      const badge = empty ? null : el("span", { class: "badge " + { owned: "ok", missing: "warn", nosave: "" }[s.status] },
        { owned: t("持有"), missing: t("未持有"), nosave: t("未讀存檔") }[s.status]);
      const box = el("div", { class: "cslot" }, el("div", { class: "cslot-head" },
        s.slotColor >= 0 ? el("span", { class: "dot", title: t("槽位顏色：{c}", { c: colorName(s.slotColor) }), style: `background:${COLOR_HEX[s.slotColor]}` })
          : el("span", { class: "dot", title: t("尚未選擇容器"), style: "background:transparent;border-color:#555" }),
        el("button", { class: "pick" + (empty ? " empty" : ""), title: ro ? (empty ? "" : t("點選在「遺物」分頁顯示")) : t("點選從存檔中選擇遺物"),
          onclick: () => (ro ? showSavedSlot(kind, i) : chooseForSlot(kind, i)) },
          empty ? t("{slot}：（空）", { slot: kindLabel(kind, i) }) : t("{slot}：{name}", { slot: kindLabel(kind, i), name: s.name })),
        badge,
        el("button", { class: "ib", title: t("用這件遺物的詞條開啟抽選器"), disabled: empty,
          onclick: () => { const x = c[kind][i]; if (x) loadRelicIntoPicker(x.relic, x.effects, x.curses); } }, "⇢"),
        ro ? el("button", { class: "ib", title: t("把這件遺物複製到自訂組合…"), disabled: empty, onclick: (e) => copySavedSlot(kind, i, e.currentTarget) }, "＋")
          : el("button", { class: "ib", title: t("清空這一格"), disabled: empty, onclick: () => setComboSlot(kind, i, null) }, "✕")));
      if (!empty) {
        const body = el("div", { class: "cslot-body" });
        s.effects.forEach((e, j) => {
          body.append(el("div", {}, "・" + e.name));
          if (s.curses[j]) body.append(el("div", { class: "cu" }, "　└ " + s.curses[j].name));
        });
        s.issues.forEach((x) => body.append(el("div", { class: x.level === "error" ? "bad" : "warn" }, (x.level === "error" ? "✗ " : "⚠ ") + x.msg)));
        box.append(body);
      }
      return box;
    }));
  }
  const effs = [...ev.effects].sort((a, b) => (a.curse - b.curse) || (a.inactive - b.inactive));
  $(`#${prefix}-summary`).replaceChildren(...(effs.length ? effs.map((e) => el("div", {
    class: "summary-row" + (e.inactive ? " inactive" : "") + (e.curse ? " curse" : ""),
  }, e.curse ? "└ " : "・", el("span", { class: "nm" }, e.name), e.count > 1 ? el("span", { class: "cnt" }, ` ×${e.count}`) : "",
  e.heroes.length ? el("span", { class: "tag hero" }, e.heroes.map(heroName).join("/")) : "",
  e.note ? el("div", { class: "note" }, e.note) : "")) : [el("span", { class: "hint" }, t("（還沒有放入遺物）"))]));
}

async function setComboSlot(kind, i, slot) {
  const c = currentCombo();
  if (!c) return;
  const next = { ...c, [kind]: [...c[kind]] };
  next[kind][i] = slot;
  try { await storeCombo(next); } catch (e) { msg("✗ " + e.message, "err"); }
}

function chooseForSlot(kind, i) {
  const c = currentCombo();
  if (!c) return;
  if (!S.audit || L.slot === null) {
    msg(t("請先讀取存檔：在「存檔檢查」分頁選擇存檔，再按遺物庫的「讀取存檔」"), "warn");
    return;
  }
  const v = vesselOf(c);
  const rows = libRows().filter((r) => slotFits(v, kind, i, relicInfo(r.id)));
  if (!rows.length) { msg(t("存檔中沒有可以放進{slot}的遺物", { slot: kindLabel(kind, i) }), "warn"); return; }
  const modal = $("#chooser-modal");
  $("#chooser-title").textContent = t("選擇放進{slot}的遺物", { slot: kindLabel(kind, i) });
  $("#chooser-cancel").textContent = t("取消");
  const close = () => { modal.classList.add("hidden"); document.removeEventListener("keydown", onEsc); };
  const onEsc = (ev) => { if (ev.key === "Escape") close(); };
  const fill = () => {
    const words = $("#chooser-search").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    $("#chooser-list").replaceChildren(...rows.filter((r) => {
      const hay = [r.name, ...r.effects.map((e) => e.name), ...r.curses.filter(Boolean).map((x) => x.name)].join(" ").toLowerCase();
      return words.every((w) => hay.includes(w));
    }).map((r) => relicItem(r, () => { close(); setComboSlot(kind, i, makeSlot(r)); }, false)));
  };
  $("#chooser-search").value = "";
  $("#chooser-search").oninput = fill;
  $("#chooser-cancel").onclick = close;
  modal.onclick = (ev) => { if (ev.target === modal) close(); };
  document.addEventListener("keydown", onEsc);
  fill();
  modal.classList.remove("hidden");
  setTimeout(() => $("#chooser-search").focus(), 0);
}

function downloadJson(doc, name) {
  const safe = (name || "combos").replace(/[\\/:*?"<>|]/g, "").trim() || "combos";
  const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(doc, null, 1)], { type: "application/json" })), download: `${safe}.json` });
  document.body.append(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 0);
}

function comboMoreMenu() {
  const c = currentCombo();
  popupMenu($("#btn-combo-more"), [
    { label: t("複製目前組合"), disabled: !c, fn: () => duplicateCombo(c) },
    { label: t("重新命名…"), disabled: !c, fn: async () => {
      const name = await showModal({ title: t("重新命名"), message: t("組合名稱："), inputDefault: c.name, okText: t("確定") });
      if (name && name.trim()) storeCombo({ ...c, name: name.trim().slice(0, 60) }).catch((e) => msg("✗ " + e.message, "err"));
    } },
    { label: t("刪除目前組合"), disabled: !c, fn: async () => {
      if (!await showModal({ title: t("刪除遺物組合"), message: t("確定刪除「{name}」？", { name: c.name }), okText: t("刪除") })) return;
      try {
        S.combos = (await api("/api/combos/delete", { id: c.id })).combos;
        msg(t("已刪除遺物組合：{name}", { name: c.name }), "ok");
        renderCombos(); renderLibList();
      } catch (e) { msg("✗ " + e.message, "err"); }
    } },
    "-",
    { label: t("匯入 JSON…"), fn: () => $("#combo-file").click() },
    { label: t("匯出目前組合…"), disabled: !c, fn: () => exportCombos([c.id], c.name) },
    { label: t("匯出全部組合…"), disabled: !S.combos.length, fn: () => exportCombos(null, t("遺物組合")) },
  ]);
}

async function duplicateCombo(c) {
  if (!c) return;
  const name = (c.readonly ? c.name : t("{name} 的複本", { name: c.name })).slice(0, 60);
  try {
    await storeCombo({ ...c, id: "", name });
    if (c.readonly) { switchLibTab("combos"); msg(t("已複製為自訂組合：{name}", { name })); }
  } catch (e) { msg("✗ " + e.message, "err"); }
}

// ---- in-game combinations (read-only)
function openCombo(c) {
  if (c.readonly) { L.savedId = c.id; switchLibTab("saved"); renderSaved(); }
  else { L.comboId = c.id; switchLibTab("combos"); renderCombos(); }
}

function renderSaved() {
  const list = savePresets(), sel = $("#saved-select");
  if (!list.some((c) => c.id === L.savedId)) L.savedId = list.length ? list[0].id : null;
  sel.replaceChildren(...list.map((c) => el("option", { value: c.id }, c.name + (c.equipped ? t("（裝備中）") : ""))));
  if (L.savedId) sel.value = L.savedId;
  $("#saved-view").classList.toggle("hidden", !list.length);
  $("#saved-hint").classList.toggle("hidden", list.length > 0);
  $("#btn-saved-more").disabled = !list.length;
  if (!list.length) {
    const s = S.audit && S.audit.slots.find((x) => x.index === L.slot);
    $("#saved-hint").textContent = !s ? t("讀取存檔後，這裡會列出遊戲中儲存的遺物組合，以及每個角色目前裝備的遺物。")
      : s.loadoutNote ? t("無法讀取這個角色欄位的遊戲內組合（{e}）。", { e: s.loadoutNote })
        : t("這個角色欄位沒有遊戲內組合，也沒有裝備遺物。");
    return;
  }
  const c = savedCurrent(), v = vesselOf(c);
  $("#saved-info").replaceChildren(
    el("b", {}, (c.source === "preset" ? t("遊戲內組合") : t("目前裝備")) + (c.equipped ? t("（裝備中）") : "")),
    "　" + (c.hero ? heroName(c.hero) : "") + "　",
    el("span", { class: "hint" }, v ? v.label : t("容器 {id}", { id: c.vessel })),
    el("div", { class: "hint" }, t("唯讀。按各槽的「＋」把單件遺物複製到自訂組合，或從「更多」複製整組。")));
  evaluateCombo("saved");
}

function savedRelic(kind, i) {
  const c = savedCurrent(), s = c && c[kind][i];
  if (!s) return null;
  const sig = slotSig(s);
  return libRows().find((r) => r.sig === sig)
    || { id: s.relic, rawEffects: s.effects, rawCurses: s.curses,
      name: (L.savedEv && L.savedEv.slots[kind][i] && L.savedEv.slots[kind][i].name) || String(s.relic) };
}

function showSavedSlot(kind, i) {
  const r = savedRelic(kind, i);
  if (!r || r.handle === undefined) return;
  for (const id of ["#lib-kind", "#lib-status", "#lib-cat", "#lib-hero", "#lib-search"]) $(id).value = "";
  L.colors = new Set([0, 1, 2, 3]);
  buildLibFilters();
  L.sel = r.handle;
  switchLibTab("relics");
  renderLibList();
}

async function copySavedSlot(kind, i, anchor, cid) {
  const r = savedRelic(kind, i), c = savedCurrent();
  if (!r) return;
  if (cid === undefined) {
    popupMenu(anchor || $("#btn-saved-more"), [
      ...S.combos.map((x) => ({ label: x.name, fn: () => copySavedSlot(kind, i, anchor, x.id) })),
      ...(S.combos.length ? ["-"] : []),
      { label: t("＋ 新增組合…"), fn: () => copySavedSlot(kind, i, anchor, null) },
    ]);
    return;
  }
  try {
    if (cid === null) {
      const name = await showModal({ title: t("新增遺物組合"), message: t("組合名稱："), inputDefault: "", okText: t("確定") });
      if (!name || !name.trim()) return;
      const made = await storeCombo({ name: name.trim().slice(0, 60), hero: c.hero, vessel: c.vessel, note: "",
        normal: [null, null, null], deep: [null, null, null] });
      cid = made.id;
    }
    await addRelicToCombo(r, cid, anchor);
    renderSaved();
  } catch (e) { msg("✗ " + e.message, "err"); }
}

function savedMoreMenu() {
  const c = savedCurrent();
  if (!c) return;
  popupMenu($("#btn-saved-more"), [
    { label: t("複製整組為自訂組合"), fn: () => duplicateCombo(c) },
    { label: t("匯出這個組合…"), fn: () => exportCombos([c.id], c.name) },
  ]);
}

async function exportCombos(ids, name) {
  try {
    const doc = await api("/api/combos/export", { ids, slot: L.slot });
    downloadJson(doc, name);
    msg(t("已匯出 {n} 個遺物組合到 {path}", { n: doc.combos.length, path: `${name}.json` }));
  } catch (e) { msg("✗ " + e.message, "err"); }
}

async function importCombosFile(file) {
  try {
    let doc;
    try { doc = JSON.parse((await file.text()).replace(/^﻿/, "")); } catch (e) { throw new Error(t("無法讀取遺物組合檔: {e}", { e: e.message })); }
    const r = await api("/api/combos/import", { doc });
    S.combos = r.combos;
    if (r.added.length) L.comboId = r.added[0];
    msg(r.message);
    switchLibTab("combos");
    renderCombos(); renderLibList();
  } catch (e) { msg("✗ " + e.message, "err"); }
}

function renderLibrary() {
  renderLibChars();
  renderLibList();
  renderCombos();
  renderSaved();
}

function setupLibrary(d) {
  S.vessels = d.vessels || [];
  S.relics = d.relics || {};
  S.combos = d.combos || [];
  buildLibFilters();
  $("#btn-lib").onclick = () => setLibOpen(!L.open);
  document.querySelectorAll("#lib-tabs .tab").forEach((b) => b.onclick = () => switchLibTab(b.dataset.tab));
  $("#btn-lib-read").onclick = () => run("#btn-lib-read", runAudit);
  $("#btn-lib-open").onclick = () => $("#lib-save-file").click();
  $("#lib-save-file").onchange = (ev) => {
    const f = ev.target.files[0];
    ev.target.value = "";
    if (f) run("#btn-lib-open", () => auditFile(f));
  };
  $("#lib-char").onchange = (ev) => { L.slot = ev.target.value === "" ? null : Number(ev.target.value); renderLibList(); renderCombos(); renderSaved(); };
  for (const id of ["#lib-kind", "#lib-status", "#lib-cat", "#lib-hero"]) $(id).onchange = renderLibList;
  $("#lib-search").oninput = renderLibList;
  $("#lib-reset").onclick = () => {
    for (const id of ["#lib-kind", "#lib-status", "#lib-cat", "#lib-hero", "#lib-search"]) $(id).value = "";
    L.colors = new Set([0, 1, 2, 3]);
    buildLibFilters(); renderLibList();
  };
  $("#btn-lib-add").onclick = () => {
    const r = selectedRelic();
    if (!r) return;
    const err = (e) => msg("✗ " + e.message, "err");
    popupMenu($("#btn-lib-add"), [
      ...S.combos.map((c) => ({ label: c.name, fn: () => addRelicToCombo(r, c.id).catch(err) })),
      ...(S.combos.length ? ["-"] : []),
      { label: t("＋ 新增組合…"), fn: () => addRelicToCombo(r, null).catch(err) },
    ]);
  };
  $("#btn-lib-picker").onclick = () => { const r = selectedRelic(); if (r) loadRelicIntoPicker(r.id, r.rawEffects, r.rawCurses); };
  $("#combo-select").onchange = (ev) => { L.comboId = ev.target.value; renderCombos(); };
  $("#btn-combo-new").onclick = () => newCombo().catch((e) => msg("✗ " + e.message, "err"));
  $("#btn-combo-more").onclick = comboMoreMenu;
  $("#saved-select").onchange = (ev) => { L.savedId = ev.target.value; renderSaved(); };
  $("#btn-saved-more").onclick = savedMoreMenu;
  $("#combo-file").onchange = (ev) => { const f = ev.target.files[0]; ev.target.value = ""; if (f) importCombosFile(f); };
  const err = (e) => msg("✗ " + e.message, "err");
  $("#combo-hero").onchange = (ev) => {
    const c = currentCombo(); if (!c) return;
    const v = vesselOf(c), hero = ev.target.value;
    storeCombo({ ...c, hero, vessel: !v || !v.hero || v.hero === hero ? c.vessel : null }).catch(err);
  };
  $("#combo-vessel").onchange = (ev) => {
    const c = currentCombo(); if (!c) return;
    const vid = ev.target.value === "" ? null : Number(ev.target.value);
    const v = S.vessels.find((x) => x.id === vid);
    storeCombo({ ...c, vessel: vid, hero: v && v.hero ? v.hero : c.hero }).catch(err);
  };
  $("#combo-note").onchange = (ev) => { const c = currentCombo(); if (c && ev.target.value !== c.note) storeCombo({ ...c, note: ev.target.value }).catch(err); };
  setLibOpen(Boolean(d.settings.sidebarOpen), false);
  renderLibrary();
}

// ------------------------------------------------------------------ init
async function init() {
  captureStaticTexts();
  const d = await api("/api/init");
  S.lang = d.language; S.catalog = d.catalog || {};
  applyStaticTranslations();
  S.effects = d.effects; S.idx = new Map(d.effects.map((e) => [e.id, e]));
  S.categoryGroups = d.categoryGroups || [];
  S.groupLabels = d.groups; S.normalGroups = d.normalGroups; S.deepGroups = d.deepGroups;
  S.presets = d.settings.presets || [];
  S.baseLoaded = Boolean(d.baseLoaded);
  S.liveSupported = d.liveSupported; S.platform = d.platform;
  $("#reg-path").value = d.settings.regulation || "";
  $("#out-path").value = d.settings.out || "";
  $("#base-info").textContent = d.baseInfo || t("尚未載入。即時寫入與匯出需要原版 regulation.bin（遊戲資料夾 Game\\regulation.bin）。");
  updateBaseBadge();

  $("#lang").replaceChildren(...Object.entries(d.languages).map(([code, label]) => el("option", { value: code, selected: code === S.lang }, label)));
  $("#lang").onchange = (ev) => switchLanguage(ev.target.value);
  $("#dlc").onchange = (ev) => { S.dlc = ev.target.checked; changed(); };

  document.querySelectorAll("#mode-seg button").forEach((b) => b.onclick = () => setMode(b.dataset.mode));

  document.querySelectorAll("#apply-tabs .tab").forEach((b) => b.onclick = () => switchTab(b.dataset.tab));

  $("#preset-select").onchange = (ev) => {
    const name = ev.target.value;
    $("#btn-preset-del").disabled = !name;
    const p = modePresets().find((x) => x.name === name);
    if (!p) return;
    S.slots = (p.slots || [null, null, null]).slice(0, 3).map((x) => (x !== null && S.idx.has(x) ? x : null));
    while (S.slots.length < 3) S.slots.push(null);
    S.curses = (p.curses || [null, null, null]).slice(0, 3).map((x) => (x !== null && S.idx.has(x) ? x : null));
    while (S.curses.length < 3) S.curses.push(null);
    changed();
  };
  $("#btn-preset-save").onclick = savePreset;
  $("#btn-preset-del").onclick = deletePreset;

  $("#btn-random").onclick = randomCombo;
  $("#btn-clear").onclick = () => { S.slots = [null, null, null]; S.curses = [null, null, null]; changed(); };
  $("#btn-clear-log").onclick = () => $("#messages").replaceChildren();

  async function loadRegulation(path) {
    const r = await api("/api/settings", { regulation: path });
    S.baseLoaded = Boolean(r.baseLoaded);
    updateBaseBadge();
    $("#base-info").textContent = r.message || "";
    msg(r.message || t("已儲存設定"));
    changed();
    await refreshBackup();
  }
  $("#btn-load").onclick = () => run("#btn-load", () => loadRegulation($("#reg-path").value));
  $("#btn-detect").onclick = () => run("#btn-detect", async () => {
    const r = await api("/api/detect", {});
    msg(r.message, r.regulation.length ? "ok" : "warn");
    if (r.regulation.length) {
      $("#reg-path").value = r.regulation[0];
      await loadRegulation(r.regulation[0]);
    }
  });
  $("#btn-backup").onclick = () => run("#btn-backup", async () => {
    const r = await api("/api/backup/create", {});
    msg("✓ " + r.message); renderBackup(r.status);
  });
  $("#btn-backup-open").onclick = () => run("#btn-backup-open", async () => {
    const r = await api("/api/backup/open", {});
    if (!S.liveSupported) msg(t("備份資料夾：") + r.message);
  });
  $("#auto-backup").onchange = (ev) => api("/api/settings", { autoBackup: ev.target.checked }).catch((e) => msg(e.message, "err"));
  $("#btn-sim").onclick = () => run("#btn-sim", async () => {
    const r = await api("/api/simulate", request());
    showWarnings(r.warnings);
    msg(t("模擬完成：套用 {n} 個來源、修改 {rows} 列（尚未寫入）", { n: r.families.length, rows: r.rows }));
    renderSim(r);
    switchTab("sim");
  });
  $("#btn-export").onclick = () => run("#btn-export", async () => {
    const r = await api("/api/export", { ...request(), out: $("#out-path").value });
    showWarnings(r.warnings); msg("✓ " + r.message); refreshBackup();
  });
  $("#btn-live").onclick = async () => {
    const ok = await showModal({
      title: t("寫入遊戲記憶體"),
      message: t("確定要把目前的選擇寫入執行中的遊戲嗎？\n（遊戲需以關閉 EAC 的方式啟動；重開遊戲即恢復原狀）"),
      okText: t("確定"),
    });
    if (!ok) return;
    run("#btn-live", async () => {
      const r = await api("/api/live/force", request());
      showWarnings(r.warnings); msg("✓ " + r.message); refreshBackup();
    });
  };
  $("#btn-audit").onclick = () => run("#btn-audit", runAudit);
  $("#btn-save-detect").onclick = () => run("#btn-save-detect", async () => {
    const r = await api("/api/save/files", {});
    renderSaveFiles(r.files);
    if (r.files.length) $("#save-path").value = r.files[0];
    else msg(t("找不到遊戲存檔（%APPDATA%\\Nightreign）"), "warn");
  });
  $("#audit-bad-only").onchange = renderAudit;
  $("#btn-live-restore").onclick = () => run("#btn-live-restore", async () => msg("✓ " + (await api("/api/live/restore", {})).message));
  $("#btn-live-status").onclick = () => run("#btn-live-status", async () => {
    const r = await api("/api/live/status", {});
    msg(r.message, r.eacActive ? "err" : "ok");           // EAC detected -> red
  });

  renderPresets();
  renderBackup(d.backup);
  renderSaveFiles(d.saveFiles || []);
  setupDisclaimer(d.disclaimer);
  setupLibrary(d);
  renderSlots(); renderCheck(); updateButtons();
}

init().catch((e) => msg(t("初始化失敗：") + e.message, "err"));
