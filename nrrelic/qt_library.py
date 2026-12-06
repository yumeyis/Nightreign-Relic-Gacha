# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Collapsible side panel of the desktop UI: the relics in the save (relic library) and the user's relic
combinations (nrrelic/combos.py), plus the in-game presets / equipped relics read from the save (read-only).
Read-only towards the save; the user's combinations are stored in combos.json.

Presentation only: the logic is in RelicService / nrrelic.combos. Imported lazily by qt_app.MainWindow.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMenu, QMessageBox, QPushButton, QSizePolicy, QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from . import combos as cb
from .i18n import name_of, t
from .qt_app import BAD, BLUE, DIM, GOLD, GOLD2, OK, WARN, hero_name, scrollable
from .service import ServiceError

COLOR_HEX = {0: "#d0574a", 1: "#5a8fd8", 2: "#d8b84a", 3: "#5fb36a", 4: "#d8d4c8"}
ROW_ROLE = Qt.UserRole + 30
KIND_LABEL = {"normal": "一般槽 {n}", "deep": "深夜槽 {n}"}


def dot_icon(colors: list[int], size: int = 12, gap_after: int | None = None) -> QIcon:
    """Row of colored dots (relic color, or the 6 slots of a vessel with a gap after the normal slots)."""
    n = len(colors)
    extra = 6 if gap_after is not None else 0
    pm = QPixmap(n * (size + 2) + extra, size + 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    x = 1
    for i, c in enumerate(colors):
        col = QColor(COLOR_HEX.get(c, DIM))
        p.setBrush(col)
        p.setPen(QPen(col.darker(140), 1))
        p.drawEllipse(x, 1, size - 1, size - 1)
        x += size + 2
        if gap_after is not None and i == gap_after:
            x += extra
    p.end()
    return QIcon(pm)


def esc(s) -> str:
    return html.escape(str(s))


def kind_label(kind: str, i: int) -> str:
    return t(KIND_LABEL[kind], n=i + 1)


def relic_lines(row: dict) -> str:
    """Effects (with their curse under them) of an audit / evaluate row, as rich text."""
    out = []
    curses = row.get("curses") or []
    for i, e in enumerate(row["effects"]):
        out.append(f"<div>・{esc(e['name'])}</div>")
        c = curses[i] if i < len(curses) else None
        if c:
            out.append(f"<div style='color:#e89a91'>　└ {esc(c['name'])}</div>")
    for c in curses[len(row["effects"]):]:
        if c:
            out.append(f"<div style='color:#e89a91'>　└ {esc(c['name'])}</div>")
    return "".join(out) or f"<div style='color:{DIM}'>—</div>"


class RelicChooser(QDialog):
    """Pick one of the save's relics that fits a combination slot."""

    def __init__(self, parent, title: str, rows: list[dict]):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(520, 560)
        self.rows, self.chosen = rows, None
        lay = QVBoxLayout(self)
        self.search = QLineEdit(placeholderText=t("搜尋遺物或詞條名稱…"))
        self.search.setClearButtonEnabled(True)
        lay.addWidget(self.search)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        foot = QHBoxLayout()
        foot.addStretch()
        b_cancel, b_ok = QPushButton(t("取消")), QPushButton(t("確定"), objectName="primary")
        b_cancel.clicked.connect(self.reject)
        b_ok.clicked.connect(lambda: self._accept(self.list.currentItem()))
        foot.addWidget(b_cancel)
        foot.addWidget(b_ok)
        lay.addLayout(foot)
        self.search.textChanged.connect(self.refill)
        self.list.itemActivated.connect(self._accept)
        self.refill()

    def refill(self):
        q = self.search.text().strip().lower()
        self.list.clear()
        for r in self.rows:
            text = LibraryPanel.item_text(r)
            if q and not all(w in text.lower() for w in q.split()):
                continue
            it = QListWidgetItem(dot_icon([r["color"]]), text)
            it.setData(ROW_ROLE, r)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _accept(self, it):
        if it is not None:
            self.chosen = it.data(ROW_ROLE)
            self.accept()


class SlotRow(QFrame):
    """One slot of the combination editor."""

    def __init__(self, panel: "LibraryPanel", kind: str, i: int, saved: bool = False):
        """saved: a slot of an in-game combination (read-only; ＋ copies the relic into an own combination)."""
        super().__init__(objectName="slot")
        self.panel, self.kind, self.i, self.saved = panel, kind, i, saved
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 4)
        v.setSpacing(2)
        h = QHBoxLayout()
        h.setSpacing(6)
        self.dot = QLabel()
        h.addWidget(self.dot)
        self.pick = QPushButton(objectName="pick")
        self.pick.setToolTip("" if saved else t("點選從存檔中選擇遺物"))
        self.pick.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.pick.clicked.connect(lambda: panel.show_saved_slot(kind, i) if saved else panel.choose_for_slot(kind, i))
        h.addWidget(self.pick, 1)
        self.status = QLabel(objectName="badgeDim")
        h.addWidget(self.status)
        self.b_send = QPushButton("⇢", objectName="iconBtn")
        self.b_send.setToolTip(t("用這件遺物的詞條開啟抽選器"))
        self.b_send.clicked.connect(lambda: panel.send_slot_to_picker(kind, i, saved))
        if saved:
            self.b_clear = QPushButton("＋", objectName="iconBtn")
            self.b_clear.setToolTip(t("把這件遺物複製到自訂組合…"))
            self.b_clear.clicked.connect(lambda: panel.copy_saved_slot(kind, i, self.b_clear))
        else:
            self.b_clear = QPushButton("✕", objectName="iconBtn")
            self.b_clear.setToolTip(t("清空這一格"))
            self.b_clear.clicked.connect(lambda: panel.set_combo_slot(kind, i, None))
        h.addWidget(self.b_send)
        h.addWidget(self.b_clear)
        v.addLayout(h)
        self.body = QLabel(wordWrap=True, textFormat=Qt.RichText)
        self.body.setContentsMargins(20, 0, 0, 0)
        v.addWidget(self.body)

    def render(self, s: dict | None):
        ro = self.saved
        color = s["slotColor"] if s else -1
        self.dot.setPixmap(dot_icon([color]).pixmap(14, 14) if color >= 0 else QPixmap())
        self.dot.setToolTip(t("槽位顏色：{c}", c=cb.color_name(color)) if color >= 0 else t("尚未選擇容器"))
        empty = s is None or s.get("empty")
        self.pick.setProperty("empty", empty)
        self.pick.style().unpolish(self.pick)
        self.pick.style().polish(self.pick)
        self.b_send.setEnabled(not empty)
        self.b_clear.setEnabled(not empty)
        if empty:
            self.pick.setText(t("{slot}：（空）", slot=kind_label(self.kind, self.i)))
            self.status.setVisible(False)
            self.body.setVisible(False)
            return
        self.pick.setText(t("{slot}：{name}", slot=kind_label(self.kind, self.i), name=s["name"]))
        self.pick.setToolTip(t("{name}\n點選在「遺物」分頁顯示", name=s["name"]) if ro
                             else f"{s['name']}\n" + t("點選從存檔中選擇遺物"))
        body = relic_lines(s) + "".join(
            f"<div style='color:{BAD if x['level'] == 'error' else WARN}'>{'✗' if x['level'] == 'error' else '⚠'} "
            f"{esc(x['msg'])}</div>" for x in s["issues"])
        self.body.setText(body)
        self.body.setVisible(True)
        label, name = {"owned": (t("持有"), "badgeOk"), "missing": (t("未持有"), "badgeWarn"),
                       "nosave": (t("未讀存檔"), "badgeDim")}[s["status"]]
        self.status.setText(label)
        self.status.setObjectName(name)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setVisible(True)


class LibraryPanel(QFrame):
    def __init__(self, win):
        super().__init__()
        self.win, self.svc = win, win.svc
        self.audit: dict | None = None
        self.colors = {0, 1, 2, 3}
        self.ev: dict | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        box = QFrame(objectName="libBox")
        lay.addWidget(box)
        v = QVBoxLayout(box)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(6)

        title = QLabel(f"<b style='color:{GOLD2}'>{t('遺物庫')}</b>　"
                       f"<span style='color:{DIM};font-size:9pt'>{t('只讀取存檔，組合不會寫入遊戲')}</span>")
        v.addWidget(title)
        h = QHBoxLayout()
        self.cmb_char = QComboBox()
        self.cmb_char.currentIndexChanged.connect(self._char_changed)
        self.b_read = QPushButton(t("↻ 讀取存檔"), objectName="ghost")
        self.b_read.setToolTip(t("讀取「存檔檢查」分頁選擇的存檔"))
        self.b_read.clicked.connect(self.win._audit)
        self.b_open = QPushButton(t("📂 開啟…"), objectName="ghost")
        self.b_open.setToolTip(t("選擇其他存檔檔案來讀取（也會成為「存檔檢查」分頁的存檔）"))
        self.b_open.clicked.connect(self.win._browse_save)
        h.addWidget(self.cmb_char, 1)
        h.addWidget(self.b_read)
        h.addWidget(self.b_open)
        v.addLayout(h)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_relics(), t("遺物"))
        self.tabs.addTab(self._build_combos(), t("自訂組合"))
        self.tabs.addTab(self._build_saved(), t("存檔組合"))
        v.addWidget(self.tabs, 1)
        self.set_audit(win.audit_res)
        self.refresh_combo_list(getattr(win, "cur_combo_id", None))

    # ------------------------------------------------------------------ relic list
    def _build_relics(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 6, 4, 4)
        v.setSpacing(6)
        r0 = QHBoxLayout()
        self.search = QLineEdit(placeholderText=t("搜尋遺物、詞條名稱或 ID…"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refill)
        r0.addWidget(self.search, 1)
        self.count = QLabel(objectName="badgeDim")
        r0.addWidget(self.count)
        v.addLayout(r0)

        r1 = QHBoxLayout()
        r1.setSpacing(4)
        self.cmb_kind = QComboBox(objectName="filterCombo")
        for key, label in (("", t("全部遺物")), ("normal", t("一般遺物")), ("deep", t("深夜遺物"))):
            self.cmb_kind.addItem(label, key)
        self.cmb_kind.currentIndexChanged.connect(self.refill)
        r1.addWidget(self.cmb_kind)
        self.color_btns = {}
        for c in range(4):
            b = QPushButton(objectName="colorChip", checkable=True, checked=True)
            b.setIcon(dot_icon([c]))
            b.setToolTip(cb.color_name(c))
            b.toggled.connect(lambda on, c=c: self._color_toggled(c, on))
            r1.addWidget(b)
            self.color_btns[c] = b
        self.cmb_status = QComboBox(objectName="filterCombo")
        for key, label in (("", t("全部狀態")), ("fav", t("★ 最愛")), ("unique", t("唯一遺物")),
                           ("bad", t("有問題（不合法／需注意）")), ("unused", t("未用於任何組合")),
                           ("used", t("已用於組合")), ("ingame", t("遊戲中裝備或預設組合使用"))):
            self.cmb_status.addItem(label, key)
        self.cmb_status.currentIndexChanged.connect(self.refill)
        r1.addWidget(self.cmb_status, 1)
        v.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(4)
        self.cmb_cat = QComboBox(objectName="filterCombo")
        self.cmb_cat.addItem(t("全部詞條分類"), "")
        for group, items in self.win.data["categoryGroups"]:
            self.cmb_cat.addItem(f"── {group} ──", None)
            self.cmb_cat.model().item(self.cmb_cat.count() - 1).setEnabled(False)
            for key, label in items:
                self.cmb_cat.addItem(f"  {label}", key)
        self.cmb_cat.currentIndexChanged.connect(self.refill)
        self.cmb_hero = QComboBox(objectName="filterCombo")
        self.cmb_hero.addItem(t("全部角色"), "")
        for en in cb.HEROES:
            self.cmb_hero.addItem(t("【{hero}】可用", hero=hero_name(en)), en)
        self.cmb_hero.setToolTip(t("只列出沒有其他角色專屬詞條的遺物"))
        self.cmb_hero.currentIndexChanged.connect(self.refill)
        r2.addWidget(self.cmb_cat, 1)
        r2.addWidget(self.cmb_hero, 1)
        self.b_reset = QPushButton(t("重設篩選"), objectName="resetFilterBtn")
        self.b_reset.clicked.connect(self.reset_filters)
        r2.addWidget(self.b_reset)
        v.addLayout(r2)

        split = QSplitter(Qt.Vertical)
        self.list = QListWidget()
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setWordWrap(True)
        self.list.currentItemChanged.connect(lambda *_: self.render_detail())
        split.addWidget(self.list)
        det = QWidget()
        dv = QVBoxLayout(det)
        dv.setContentsMargins(0, 4, 0, 0)
        self.detail = QLabel(wordWrap=True, textFormat=Qt.RichText, objectName="relicCard")
        self.detail.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.detail.linkActivated.connect(self._detail_link)
        dv.addWidget(scrollable(self.detail), 1)
        bh = QHBoxLayout()
        self.b_add = QPushButton(t("＋ 加入組合…"), objectName="primary")
        self.b_add.clicked.connect(self._add_menu)
        self.b_to_picker = QPushButton(t("⇢ 開啟抽選器"), objectName="ghost")
        self.b_to_picker.setToolTip(t("用這件遺物的詞條開啟抽選器"))
        self.b_to_picker.clicked.connect(self._selected_to_picker)
        bh.addWidget(self.b_add)
        bh.addWidget(self.b_to_picker)
        bh.addStretch()
        dv.addLayout(bh)
        split.addWidget(det)
        split.setSizes([520, 200])
        v.addWidget(split, 1)
        return w

    def _color_toggled(self, c: int, on: bool):
        (self.colors.add if on else self.colors.discard)(c)
        self.refill()

    def reset_filters(self):
        for w in (self.cmb_kind, self.cmb_cat, self.cmb_hero, self.cmb_status):
            w.blockSignals(True)
            w.setCurrentIndex(0)
            w.blockSignals(False)
        for b in self.color_btns.values():
            b.blockSignals(True)
            b.setChecked(True)
            b.blockSignals(False)
        self.colors = {0, 1, 2, 3}
        self.search.clear()
        self.refill()

    def set_audit(self, res: dict | None):
        """New save read (or None): refill the character list, keeping the chosen slot if it still exists."""
        self.audit = res
        keep = self.win.lib_slot
        self.cmb_char.blockSignals(True)
        self.cmb_char.clear()
        if res is None or not res["slots"]:
            self.cmb_char.addItem(t("（尚未讀取存檔）") if res is None else t("存檔中沒有角色欄位"), None)
        else:
            for s in res["slots"]:
                self.cmb_char.addItem(t("欄位 {n}：{name}（{total} 件）", n=s["index"] + 1, name=s["name"], total=s["total"]),
                                      s["index"])
            i = self.cmb_char.findData(keep)
            self.cmb_char.setCurrentIndex(i if i >= 0 else 0)
        self.cmb_char.blockSignals(False)
        self.win.lib_slot = self.cmb_char.currentData()
        self.refill()
        if hasattr(self, "cmb_saved"):
            self.render_combo()
            self.refresh_saved_list()

    def _char_changed(self):
        self.win.lib_slot = self.cmb_char.currentData()
        self.refill()
        self.render_combo()
        self.refresh_saved_list()

    def rows(self) -> list[dict]:
        return self.svc.owned_relics(self.win.lib_slot) or []

    def all_combos(self) -> list[dict]:
        """Own combinations, then the read-only ones from the save of the chosen character."""
        return self.svc.all_combos(self.win.lib_slot)

    def ingame_handles(self) -> set[int]:
        return {h for c in self.svc.save_presets(self.win.lib_slot) for h in c["handles"] if h}

    def vessel_icon(self, c: dict) -> QIcon:
        v = self.svc.vessels.get(c["vessel"])
        return dot_icon(v["slots"] + v["deepSlots"], 9, gap_after=2) if v else QIcon()

    @staticmethod
    def combo_title(c: dict) -> str:
        if not c.get("readonly"):
            return c["name"]
        return t("［遊戲］{name}", name=c["name"]) + (t("（裝備中）") if c.get("equipped") else "")

    @staticmethod
    def item_text(r: dict) -> str:
        mark = {"ok": "", "warn": "  ⚠", "bad": "  ✗"}[r["status"]]
        head = f"{r['name']}{'  ★' if r['favorite'] else ''}{'  ' + t('深夜') if r['deep'] else ''}{mark}"
        lines = [head]
        for i, e in enumerate(r["effects"]):
            lines.append(f"　・{e['name']}")
            c = r["curses"][i] if i < len(r["curses"]) else None
            if c:
                lines.append(f"　　└ {c['name']}")
        return "\n".join(lines)

    def _match(self, r: dict, q: list[str]) -> bool:
        kind = self.cmb_kind.currentData()
        if kind and r["deep"] != (kind == "deep"):
            return False
        if r["color"] in range(4) and r["color"] not in self.colors:
            return False
        ids = [e["id"] for e in r["effects"]] + [c["id"] for c in r["curses"] if c]
        effs = [self.win.idx[i] for i in ids if i in self.win.idx]
        cat = self.cmb_cat.currentData()
        if cat and not any(cat in e["categories"] for e in effs):
            return False
        hero = self.cmb_hero.currentData()
        if hero and any(0 < len(e["heroes"]) < len(cb.HEROES) and hero not in e["heroes"] for e in effs):
            return False
        st = self.cmb_status.currentData()
        if st == "fav" and not r["favorite"] or st == "unique" and not r["unique"] or st == "bad" and r["status"] == "ok":
            return False
        if st in ("used", "unused") and bool(cb.uses(self.all_combos(), r["sig"])) != (st == "used"):
            return False
        if st == "ingame" and not r["handle"] in self.ingame_handles():
            return False
        if q:
            hay = (self.item_text(r) + f" {r['id']} " + " ".join(map(str, ids))).lower()
            return all(w in hay for w in q)
        return True

    def refill(self):
        cur = self.list.currentItem()
        keep = cur.data(ROW_ROLE)["handle"] if cur else None
        self.list.clear()
        rows = self.rows()
        q = self.search.text().strip().lower().split()
        shown = [r for r in rows if self._match(r, q)]
        for r in shown:
            it = QListWidgetItem(dot_icon([r["color"]]), self.item_text(r))
            it.setData(ROW_ROLE, r)
            if r["status"] != "ok":
                it.setForeground(QColor(BAD if r["status"] == "bad" else WARN))
            self.list.addItem(it)
            if r["handle"] == keep:
                self.list.setCurrentItem(it)
        filtered = len(shown) != len(rows)
        self.count.setText(f"{len(shown)}/{len(rows)}" if filtered else str(len(rows)))
        self.b_reset.setVisible(filtered or bool(self.search.text()))
        if self.list.currentItem() is None and self.list.count():
            self.list.setCurrentRow(0)
        self.render_detail()

    def selected(self) -> dict | None:
        it = self.list.currentItem()
        return it.data(ROW_ROLE) if it else None

    def render_detail(self):
        r = self.selected()
        self.b_add.setEnabled(r is not None)
        self.b_to_picker.setEnabled(r is not None and not r["unique"])
        if r is None:
            hint = t("在「存檔檢查」分頁選擇存檔後，按「讀取存檔」列出遺物。") if self.audit is None else t("（沒有符合條件的遺物）")
            self.detail.setText(f"<span style='color:{DIM}'>{esc(hint)}</span>")
            return
        rel = self.svc.relic_idx.get(r["id"], {})
        tags = [cb.color_name(r["color"]) if r["color"] in range(4) else "?",
                t("深夜遺物") if r["deep"] else t("一般遺物"), t("{n} 條詞條", n=r["size"])]
        if r["unique"]:
            tags.append(t("唯一遺物"))
        if r["favorite"]:
            tags.append("★")
        out = [f"<div style='color:{COLOR_HEX.get(r['color'], DIM)};font-weight:600'>● {esc(r['name'])} "
               f"<span style='color:{DIM};font-weight:normal'>{r['id']}</span></div>",
               f"<div style='color:{DIM}'>{esc(t('、').join(tags))}"
               f"{'　' + esc(rel.get('groupLabel', '')) if rel.get('groupLabel') and not r['unique'] else ''}</div>",
               ]
        used = cb.uses(self.all_combos(), r["sig"])
        if used:
            links = t("、").join(f"<a href='combo:{c['id']}' style='color:{BLUE if c.get('readonly') else GOLD}'>"
                                f"{esc(self.combo_title(c))}</a>"
                                f"<span style='color:{DIM}'>{esc(t('（{slot}）', slot=kind_label(k, i)))}</span>" for c, k, i in used)
            out.append(f"<div style='margin:4px 0'>{esc(t('用於組合：'))}{links}</div>")
        else:
            out.append(f"<div style='margin:4px 0;color:{DIM}'>{esc(t('尚未用於任何組合'))}</div>")
        for x in r["issues"]:
            out.append(f"<div style='color:{BAD if x['level'] == 'error' else WARN}'>"
                       f"{'✗' if x['level'] == 'error' else '⚠'} {esc(x['msg'])}</div>")
        out.append(relic_lines(r))
        self.detail.setText("".join(out))

    def _detail_link(self, href: str):
        if href.startswith("combo:save:"):
            self.select_saved(href[6:])
            self.tabs.setCurrentIndex(2)
        elif href.startswith("combo:"):
            self.select_combo(href[6:])
            self.tabs.setCurrentIndex(1)

    def _selected_to_picker(self):
        r = self.selected()
        if r:
            self.win.load_relic_into_picker(r["id"], r["rawEffects"], r["rawCurses"])

    def _add_menu(self):
        r = self.selected()
        if r is None:
            return
        menu = QMenu(self)
        for c in self.svc.combos():
            menu.addAction(c["name"], lambda cid=c["id"]: self.add_relic_to_combo(r, cid))
        if self.svc.combos():
            menu.addSeparator()
        menu.addAction(t("＋ 新增組合…"), lambda: self.add_relic_to_combo(r, None))
        menu.exec(self.b_add.mapToGlobal(self.b_add.rect().bottomLeft()))

    def add_relic_to_combo(self, r: dict, cid: str | None, name: str | None = None) -> bool:
        """Put a save relic into a combination (cid None = new one): first fitting empty slot, else ask which
        fitting slot to replace."""
        rel = self.svc.relic_idx.get(r["id"])
        if rel is None:
            return False
        if cid is None:
            c = self.new_combo(name)
            if c is None:
                return False
        else:
            c = next((x for x in self.svc.combos() if x["id"] == cid), None)
            if c is None:
                return False
        c = {**c, "normal": list(c["normal"]), "deep": list(c["deep"])}
        place = cb.free_slot(c, rel, self.svc.vessels)
        if place is None:
            kind = "deep" if rel["isDeep"] else "normal"
            v = self.svc.vessels.get(c["vessel"])
            fits = [i for i in range(3) if cb.slot_fits(v, kind, i, rel)]
            if not fits:
                self.win.msg(t("「{name}」的容器沒有{color}的{kind}，無法放入", name=c["name"],
                               color=cb.color_name(rel["color"]), kind=t("深夜槽") if rel["isDeep"] else t("一般槽")), "warn")
                return False
            labels = [kind_label(kind, i) for i in fits]
            choice, ok = QInputDialog.getItem(self, t("取代哪一格？"), t("「{name}」沒有空的位置，要取代：", name=c["name"]),
                                              labels, 0, False)
            if not ok:
                return False
            place = (kind, fits[labels.index(choice)])
        kind, i = place
        c[kind][i] = cb.make_slot(r["id"], r["rawEffects"], r["rawCurses"])
        self.store(c)
        self.win.msg(t("已把「{relic}」放入「{name}」的{slot}", relic=r["name"], name=c["name"], slot=kind_label(kind, i)))
        return True

    # ------------------------------------------------------------------ combinations
    def _build_combos(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 6, 4, 4)
        v.setSpacing(6)
        h = QHBoxLayout()
        h.setSpacing(4)
        self.cmb_combo = QComboBox()
        self.cmb_combo.currentIndexChanged.connect(self._combo_changed)
        h.addWidget(self.cmb_combo, 1)
        b_new = QPushButton(t("新增"), objectName="ghost")
        b_new.clicked.connect(lambda: self.new_combo())
        self.b_more = QPushButton(t("更多 ▾"), objectName="ghost")
        self.b_more.clicked.connect(self._more_menu)
        h.addWidget(b_new)
        h.addWidget(self.b_more)
        v.addLayout(h)

        self.editor = QWidget()
        ev = QVBoxLayout(self.editor)
        ev.setContentsMargins(0, 0, 0, 0)
        ev.setSpacing(6)
        hv = QHBoxLayout()
        self.cmb_c_hero = QComboBox()
        self.cmb_c_hero.addItem(t("（未指定角色）"), "")
        for en in cb.HEROES:
            self.cmb_c_hero.addItem(hero_name(en), en)
        self.cmb_c_hero.currentIndexChanged.connect(self._hero_changed)
        self.cmb_vessel = QComboBox()
        self.cmb_vessel.currentIndexChanged.connect(self._vessel_changed)
        hv.addWidget(self.cmb_c_hero)
        hv.addWidget(self.cmb_vessel, 1)
        ev.addLayout(hv)
        self.ed_note = QLineEdit(placeholderText=t("備註（選填）"))
        self.ed_note.editingFinished.connect(self._note_changed)
        ev.addWidget(self.ed_note)

        body = QWidget()
        bv = QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 4, 0)
        bv.setSpacing(4)
        self.combo_issues = QLabel(wordWrap=True, textFormat=Qt.RichText)
        bv.addWidget(self.combo_issues)
        self.slot_rows: dict[str, list[SlotRow]] = {}
        for kind, label in (("normal", t("一般遺物")), ("deep", t("深夜遺物"))):
            bv.addWidget(QLabel(f"<b style='color:{GOLD}'>{esc(label)}</b>"))
            self.slot_rows[kind] = []
            for i in range(3):
                row = SlotRow(self, kind, i)
                bv.addWidget(row)
                self.slot_rows[kind].append(row)
        bv.addWidget(QLabel(f"<b style='color:{GOLD}'>{esc(t('詞條總覽'))}</b>"))
        self.summary = QLabel(wordWrap=True, textFormat=Qt.RichText)
        bv.addWidget(self.summary)
        bv.addStretch()
        ev.addWidget(scrollable(body), 1)
        v.addWidget(self.editor, 1)
        self.empty_hint = QLabel(t("還沒有自訂組合。按「新增」建立、從「更多」匯入別人分享的 JSON，或在「存檔組合」分頁"
                                   "複製遊戲中的組合。"),
                                 objectName="hint", wordWrap=True)
        v.addWidget(self.empty_hint)
        v.addStretch()
        return w

    def current(self) -> dict | None:
        cid = self.cmb_combo.currentData()
        return next((c for c in self.svc.combos() if c["id"] == cid), None)

    def refresh_combo_list(self, select: str | None = None):
        combos = self.svc.combos()
        select = select if select is not None else self.cmb_combo.currentData()
        self.cmb_combo.blockSignals(True)
        self.cmb_combo.clear()
        for c in combos:
            self.cmb_combo.addItem(self.vessel_icon(c), c["name"], c["id"])
        i = self.cmb_combo.findData(select)
        self.cmb_combo.setCurrentIndex(i if i >= 0 else 0)
        self.cmb_combo.blockSignals(False)
        self.editor.setVisible(bool(combos))
        self.empty_hint.setVisible(not combos)
        self.b_more.setEnabled(True)
        self._combo_changed()

    def select_combo(self, cid: str):
        i = self.cmb_combo.findData(cid)
        if i >= 0:
            self.cmb_combo.setCurrentIndex(i)

    def _combo_changed(self):
        self.win.cur_combo_id = self.cmb_combo.currentData()
        c = self.current()
        if c is None:
            self.ev = None
            return
        self.cmb_c_hero.blockSignals(True)
        self.cmb_c_hero.setCurrentIndex(max(0, self.cmb_c_hero.findData(c["hero"])))
        self.cmb_c_hero.blockSignals(False)
        self._fill_vessels(c)
        self.ed_note.setText(c["note"])
        self.render_combo()

    def _fill_vessels(self, c: dict):
        self.cmb_vessel.blockSignals(True)
        self.cmb_vessel.clear()
        self.cmb_vessel.addItem(t("（未選擇容器）"), None)
        for v in self.svc.vessels.values():
            if v["hero"] in ("", c["hero"]) or not c["hero"]:
                self.cmb_vessel.addItem(dot_icon(v["slots"] + v["deepSlots"], 10, gap_after=2),
                                        cb.vessel_label(v, hero_name), v["id"])
        self.cmb_vessel.setCurrentIndex(max(0, self.cmb_vessel.findData(c["vessel"])))
        self.cmb_vessel.blockSignals(False)

    def store(self, c: dict):
        try:
            c = self.svc.save_combo(c)
        except ServiceError as e:
            self.win.msg("✗ " + str(e), "err")
            return
        self.refresh_combo_list(c["id"])
        self.refill()

    def _hero_changed(self):
        c = self.current()
        if c is None:
            return
        hero = self.cmb_c_hero.currentData()
        v = self.svc.vessels.get(c["vessel"])
        vessel = c["vessel"] if v is None or not v["hero"] or v["hero"] == hero else None
        self.store({**c, "hero": hero, "vessel": vessel})

    def _vessel_changed(self):
        c = self.current()
        if c is not None:
            vid = self.cmb_vessel.currentData()
            v = self.svc.vessels.get(vid)
            self.store({**c, "vessel": vid, "hero": v["hero"] if v and v["hero"] else c["hero"]})

    def _note_changed(self):
        c = self.current()
        if c is not None and self.ed_note.text() != c["note"]:
            self.store({**c, "note": self.ed_note.text()})

    def set_combo_slot(self, kind: str, i: int, slot: dict | None):
        c = self.current()
        if c is None:
            return
        c = {**c, kind: list(c[kind])}
        c[kind][i] = slot
        self.store(c)

    def render_combo(self):
        c = self.current() if hasattr(self, "cmb_combo") else None
        if c is None:
            return
        self.ev = self.render_eval(c, self.slot_rows, self.combo_issues, self.summary)

    def render_eval(self, c: dict, slot_rows: dict, issues: QLabel, summary: QLabel) -> dict | None:
        """Evaluate a combination against the chosen save character and render it into the given widgets."""
        try:
            ev = self.svc.evaluate_combo(c, self.win.lib_slot)
        except ServiceError as e:
            self.win.msg("✗ " + str(e), "err")
            return None
        for kind in cb.KINDS:
            for i, row in enumerate(slot_rows[kind]):
                row.render(ev["slots"][kind][i])
        lv = {"error": (BAD, "✗"), "warn": (WARN, "⚠"), "info": (DIM, "ⓘ")}
        parts = []
        if ev["filled"]:
            if ev["missing"] or ev["owned"]:
                col = OK if not ev["missing"] else WARN
                parts.append(f"<div style='color:{col}'>{esc(t('存檔中持有 {a}／{b} 件', a=ev['owned'], b=ev['filled']))}</div>")
        if c.get("unresolved"):
            parts.append(f"<div style='color:{WARN}'>⚠ {esc(t('有 {n} 件遺物在存檔中找不到（可能已賣掉），該格顯示為空', n=c['unresolved']))}</div>")
        parts += [f"<div style='color:{lv[x['level']][0]}'>{lv[x['level']][1]} {esc(x['msg'])}</div>" for x in ev["issues"]]
        issues.setText("".join(parts))
        issues.setVisible(bool(parts))
        if not ev["effects"]:
            summary.setText(f"<span style='color:{DIM}'>{esc(t('（還沒有放入遺物）'))}</span>")
            return ev
        out = []
        for e in sorted(ev["effects"], key=lambda e: (e["curse"], e["inactive"])):
            color = "#e89a91" if e["curse"] else (DIM if e["inactive"] else "#e6e2d8")
            name = f"<s>{esc(e['name'])}</s>" if e["inactive"] else esc(e["name"])
            cnt = f" <b style='color:{GOLD}'>×{e['count']}</b>" if e["count"] > 1 else ""
            hero = (f" <span style='color:{BLUE}'>[{esc('/'.join(hero_name(h) for h in e['heroes']))}]</span>"
                    if e["heroes"] else "")
            note = f"<br><span style='color:{WARN};font-size:9pt'>　{esc(e['note'])}</span>" if e["note"] else ""
            out.append(f"<div style='color:{color}'>{'└ ' if e['curse'] else '・'}{name}{cnt}{hero}{note}</div>")
        summary.setText("".join(out))
        return ev

    def choose_for_slot(self, kind: str, i: int):
        c = self.current()
        if c is None:
            return
        if self.svc.owned_relics(self.win.lib_slot) is None:
            self.win.msg(t("請先讀取存檔：在「存檔檢查」分頁選擇存檔，再按遺物庫的「讀取存檔」"), "warn")
            return
        v = self.svc.vessels.get(c["vessel"])
        rows = [r for r in self.rows() if cb.slot_fits(v, kind, i, self.svc.relic_idx.get(r["id"]))]
        if not rows:
            self.win.msg(t("存檔中沒有可以放進{slot}的遺物", slot=kind_label(kind, i)), "warn")
            return
        dlg = RelicChooser(self, t("選擇放進{slot}的遺物", slot=kind_label(kind, i)), rows)
        if dlg.exec() and dlg.chosen:
            r = dlg.chosen
            self.set_combo_slot(kind, i, cb.make_slot(r["id"], r["rawEffects"], r["rawCurses"]))

    def send_slot_to_picker(self, kind: str, i: int, saved: bool = False):
        c = self.saved_current() if saved else self.current()
        s = c[kind][i] if c else None
        if s:
            self.win.load_relic_into_picker(s["relic"], s["effects"], s["curses"])

    def new_combo(self, name: str | None = None, hero: str | None = None, vessel: int | None = None,
                  switch: bool = True) -> dict | None:
        if name is None:
            text, ok = QInputDialog.getText(self, t("新增遺物組合"), t("組合名稱："))
            if not ok:
                return None
            name = text
        name = name.strip()[:cb.MAX_NAME]
        if not name:
            return None
        c = cb.new_combo(name, self.cmb_hero.currentData() or "" if hero is None else hero, vessel)
        try:
            c = self.svc.save_combo(c)
        except ServiceError as e:
            self.win.msg("✗ " + str(e), "err")
            return None
        self.refresh_combo_list(c["id"])
        if switch:
            self.tabs.setCurrentIndex(1)
        return c

    def _more_menu(self):
        c = self.current()
        menu = QMenu(self)
        have = c is not None
        for label, fn, need in ((t("複製目前組合"), self.duplicate, have), (t("重新命名…"), self.rename, have),
                                (t("刪除目前組合"), self.delete, have), (None, None, False),
                                (t("匯入 JSON…"), self.import_file, True),
                                (t("匯出目前組合…"), lambda: self.export_file(False), have),
                                (t("匯出全部組合…"), lambda: self.export_file(True), have)):
            if label is None:
                menu.addSeparator()
                continue
            a = menu.addAction(label, fn)
            a.setEnabled(need)
        menu.exec(self.b_more.mapToGlobal(self.b_more.rect().bottomLeft()))

    def duplicate(self, c: dict | None = None):
        """Copy a combination (default: the current own one; or an in-game one) as a new own combination."""
        c = c or self.current()
        if c:
            name = c["name"] if c.get("readonly") else t("{name} 的複本", name=c["name"])
            copy = cb.new_combo(name[:cb.MAX_NAME])
            self.store({**c, "id": copy["id"], "name": copy["name"]})
            if c.get("readonly"):
                self.tabs.setCurrentIndex(1)
                self.win.msg(t("已複製為自訂組合：{name}", name=copy["name"]))

    def rename(self, name: str | None = None):
        c = self.current()
        if c is None:
            return
        if name is None:
            name, ok = QInputDialog.getText(self, t("重新命名"), t("組合名稱："), text=c["name"])
            if not ok:
                return
        if name.strip():
            self.store({**c, "name": name.strip()[:cb.MAX_NAME]})

    def delete(self, confirm: bool = True):
        c = self.current()
        if c is None:
            return
        if confirm and QMessageBox.question(self, t("刪除遺物組合"), t("確定刪除「{name}」？", name=c["name"])) != QMessageBox.Yes:
            return
        try:
            self.svc.delete_combo(c["id"])
        except ServiceError as e:
            self.win.msg("✗ " + str(e), "err")
            return
        self.win.msg(t("已刪除遺物組合：{name}", name=c["name"]), "info")
        self.refresh_combo_list()
        self.refill()

    def import_file(self, path: str | None = None):
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, t("匯入遺物組合"), "", t("遺物組合 (*.json);;所有檔案 (*)"))
            if not path:
                return
        try:
            res = self.svc.import_combos(path=path)
        except ServiceError as e:
            self.win.msg("✗ " + str(e), "err")
            return
        self.win.msg(res["message"])
        self.refresh_combo_list(res["added"][0] if res["added"] else None)
        self.tabs.setCurrentIndex(1)
        self.refill()

    def export_file(self, everything: bool, path: str | None = None, c: dict | None = None):
        c = c or self.current()
        if c is None:
            return
        if path is None:
            base = t("遺物組合") if everything else c["name"]
            safe = "".join(ch for ch in base if ch not in '\\/:*?"<>|').strip() or "combos"
            path, _ = QFileDialog.getSaveFileName(self, t("匯出遺物組合"), f"{safe}.json", t("遺物組合 (*.json)"))
            if not path:
                return
        try:
            doc = self.svc.export_combos(None if everything else [c["id"]], path, self.win.lib_slot)
        except ServiceError as e:
            self.win.msg("✗ " + str(e), "err")
            return
        self.win.msg(t("已匯出 {n} 個遺物組合到 {path}", n=len(doc["combos"]), path=path))

    # ------------------------------------------------------------------ in-game combinations (read-only)
    def _build_saved(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 6, 4, 4)
        v.setSpacing(6)
        h = QHBoxLayout()
        h.setSpacing(4)
        self.cmb_saved = QComboBox()
        self.cmb_saved.currentIndexChanged.connect(self.render_saved)
        h.addWidget(self.cmb_saved, 1)
        self.b_saved_more = QPushButton(t("更多 ▾"), objectName="ghost")
        self.b_saved_more.clicked.connect(self._saved_menu)
        h.addWidget(self.b_saved_more)
        v.addLayout(h)

        self.saved_view = QWidget()
        sv = QVBoxLayout(self.saved_view)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(6)
        self.saved_info = QLabel(wordWrap=True, textFormat=Qt.RichText, objectName="roBar")
        sv.addWidget(self.saved_info)
        body = QWidget()
        bv = QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 4, 0)
        bv.setSpacing(4)
        self.saved_issues = QLabel(wordWrap=True, textFormat=Qt.RichText)
        bv.addWidget(self.saved_issues)
        self.saved_rows: dict[str, list[SlotRow]] = {}
        for kind, label in (("normal", t("一般遺物")), ("deep", t("深夜遺物"))):
            bv.addWidget(QLabel(f"<b style='color:{GOLD}'>{esc(label)}</b>"))
            self.saved_rows[kind] = []
            for i in range(3):
                row = SlotRow(self, kind, i, saved=True)
                bv.addWidget(row)
                self.saved_rows[kind].append(row)
        bv.addWidget(QLabel(f"<b style='color:{GOLD}'>{esc(t('詞條總覽'))}</b>"))
        self.saved_summary = QLabel(wordWrap=True, textFormat=Qt.RichText)
        bv.addWidget(self.saved_summary)
        bv.addStretch()
        sv.addWidget(scrollable(body), 1)
        v.addWidget(self.saved_view, 1)
        self.saved_hint = QLabel(objectName="hint", wordWrap=True)
        v.addWidget(self.saved_hint)
        v.addStretch()
        self.refresh_saved_list()
        return w

    def saved_current(self) -> dict | None:
        cid = self.cmb_saved.currentData()
        return next((c for c in self.svc.save_presets(self.win.lib_slot) if c["id"] == cid), None)

    def refresh_saved_list(self, select: str | None = None):
        combos = self.svc.save_presets(self.win.lib_slot)
        select = select if select is not None else self.cmb_saved.currentData()
        self.cmb_saved.blockSignals(True)
        self.cmb_saved.clear()
        for c in combos:
            title = c["name"] + (t("（裝備中）") if c.get("equipped") else "")
            self.cmb_saved.addItem(self.vessel_icon(c), title, c["id"])
        i = self.cmb_saved.findData(select)
        self.cmb_saved.setCurrentIndex(i if i >= 0 else 0)
        self.cmb_saved.blockSignals(False)
        self.saved_view.setVisible(bool(combos))
        self.saved_hint.setVisible(not combos)
        self.b_saved_more.setEnabled(bool(combos))
        if not combos:
            slot = next((s for s in (self.audit or {}).get("slots", []) if s["index"] == self.win.lib_slot), None)
            if slot is None:
                hint = t("讀取存檔後，這裡會列出遊戲中儲存的遺物組合，以及每個角色目前裝備的遺物。")
            elif slot.get("loadoutNote"):
                hint = t("無法讀取這個角色欄位的遊戲內組合（{e}）。", e=slot["loadoutNote"])
            else:
                hint = t("這個角色欄位沒有遊戲內組合，也沒有裝備遺物。")
            self.saved_hint.setText(hint)
        self.render_saved()

    def select_saved(self, cid: str):
        i = self.cmb_saved.findData(cid)
        if i >= 0:
            self.cmb_saved.setCurrentIndex(i)

    def render_saved(self):
        c = self.saved_current()
        if c is None:
            return
        v = self.svc.vessels.get(c["vessel"])
        what = (t("遊戲內組合") if c["source"] == "preset" else t("目前裝備")) + (t("（裝備中）") if c.get("equipped") else "")
        vessel = cb.vessel_label(v, hero_name) if v else t("容器 {id}", id=c["vessel"])
        self.saved_info.setText(
            f"<b style='color:{BLUE}'>{esc(what)}</b>　{esc(hero_name(c['hero']) if c['hero'] else '')}　"
            f"<span style='color:{DIM}'>{esc(vessel)}</span><br>"
            f"<span style='color:{DIM};font-size:9pt'>{esc(t('唯讀。按各槽的「＋」把單件遺物複製到自訂組合，或從「更多」複製整組。'))}</span>")
        self.render_eval(c, self.saved_rows, self.saved_issues, self.saved_summary)

    def _saved_menu(self):
        c = self.saved_current()
        if c is None:
            return
        menu = QMenu(self)
        menu.addAction(t("複製整組為自訂組合"), lambda: self.duplicate(c))
        menu.addAction(t("匯出這個組合…"), lambda: self.export_file(False, c=c))
        menu.exec(self.b_saved_more.mapToGlobal(self.b_saved_more.rect().bottomLeft()))

    def saved_relic(self, kind: str, i: int) -> dict | None:
        """The relic in a slot of the current in-game combination, as an audit-like row (or None)."""
        c = self.saved_current()
        s = c[kind][i] if c else None
        if s is None:
            return None
        sig = cb.slot_sig(s)
        row = next((r for r in self.rows() if r["sig"] == sig), None)
        rel = self.svc.relic_idx.get(s["relic"])
        return row or {"id": s["relic"], "rawEffects": s["effects"], "rawCurses": s["curses"],
                       "name": name_of(rel) if rel else str(s["relic"])}

    def show_saved_slot(self, kind: str, i: int):
        r = self.saved_relic(kind, i)
        if r is None or "handle" not in r:
            return
        self.reset_filters()
        self.search.clear()
        for k in range(self.list.count()):
            if self.list.item(k).data(ROW_ROLE)["handle"] == r["handle"]:
                self.list.setCurrentRow(k)
                break
        self.tabs.setCurrentIndex(0)

    def copy_saved_slot(self, kind: str, i: int, anchor: QWidget | None = None, cid: str | None = "",
                        name: str | None = None) -> bool:
        """Copy one relic of an in-game combination into an own combination. cid "" = ask with a menu,
        None = a new combination (same Nightfarer and vessel as the in-game one)."""
        r, c = self.saved_relic(kind, i), self.saved_current()
        if r is None:
            return False
        if cid == "":
            menu = QMenu(self)
            for x in self.svc.combos():
                menu.addAction(self.vessel_icon(x), x["name"], lambda x=x: self.copy_saved_slot(kind, i, cid=x["id"]))
            if self.svc.combos():
                menu.addSeparator()
            menu.addAction(t("＋ 新增組合…"), lambda: self.copy_saved_slot(kind, i, cid=None))
            w = anchor or self.b_saved_more
            menu.exec(w.mapToGlobal(w.rect().bottomLeft()))
            return False
        if cid is None:
            new = self.new_combo(name, hero=c["hero"], vessel=c["vessel"], switch=False)
            if new is None:
                return False
            cid = new["id"]
        return self.add_relic_to_combo(r, cid)
