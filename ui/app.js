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
  presets: [], check: null, lastSim: null, audit: null, simStale: false, baseLoaded: false, liveSupported: false,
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

async function runAudit() {
  S.audit = await api("/api/save/audit", { path: $("#save-path").value });
  renderAudit();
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
      try { S.audit = await api("/api/save/audit", { path: S.audit.path }); renderAudit(); }
      catch (e) { S.audit = null; $("#audit").replaceChildren(); }
    }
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

  document.querySelectorAll("#mode-seg button").forEach((b) => b.onclick = () => {
    if (S.mode === b.dataset.mode) return;
    S.mode = b.dataset.mode;
    document.querySelectorAll("#mode-seg button").forEach((x) => x.classList.toggle("on", x === b));
    S.slots = [null, null, null]; S.curses = [null, null, null]; S.check = null; S.lastSim = null; S.simStale = false;
    $("#sim-stale").classList.add("hidden");
    $("#sim").replaceChildren(el("p", { class: "hint" }, t("按「模擬結果」查看每種遺物會抽出什麼。")));
    renderPresets();
    changed(); renderCheck();
  });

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
  renderSlots(); renderCheck(); updateButtons();
}

init().catch((e) => msg(t("初始化失敗：") + e.message, "err"));
