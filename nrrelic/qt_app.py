# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""黑夜君臨 遺物詞條抽選 — PySide6 desktop UI (main UI; the web UI in ui/ is kept as an alternative).

All logic lives in nrrelic.service.RelicService (shared with the web UI); this module is presentation only.
Slow operations (load / simulate / export / live / backup) run in a QThreadPool worker.
"""
from __future__ import annotations

import html
import random
import sys
import traceback
from datetime import datetime

from PySide6.QtCore import QEvent, QObject, QRect, QRunnable, QSize, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProxyStyle,
    QPushButton, QScrollArea, QSplitter, QStyle, QStyledItemDelegate, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from . import i18n
from .categories import GROUPS as CATEGORY_GROUPS
from .i18n import t
from .paths import LOG_DIR
from .service import RelicService, ServiceError

HEROES = [("Wylder", "追蹤者"), ("Guardian", "守護者"), ("Ironeye", "鐵之眼"), ("Duchess", "女爵"), ("Raider", "無賴"),
          ("Revenant", "復仇者"), ("Recluse", "隱士"), ("Executor", "執行者"), ("Scholar", "學者"), ("Undertaker", "送葬者")]
HERO_ZH = dict(HEROES)


def hero_name(en: str) -> str:
    """Nightreign nightfarer name in the current UI language."""
    return en if i18n.get_language() == i18n.EN else HERO_ZH.get(en, en)


def slot_info(mode: str, i: int) -> str:
    return [t("細膩／端正／遼闊都會有"), t("端正／遼闊會有"), t("只有遼闊會有")][i] if mode == "normal" else ""


GOLD, GOLD2, OK, BAD, WARN, DIM, BLUE = "#c9a45c", "#f0d18a", "#6fbf73", "#e0675c", "#e0b45c", "#8d8a82", "#6fa3e0"

ROLE_ID = Qt.UserRole
ROLE_NAME = Qt.UserRole + 1
ROLE_SUB = Qt.UserRole + 2
ROLE_TAGS = Qt.UserRole + 3
ROLE_REASON = Qt.UserRole + 4

CAT_ROLE_KIND = Qt.UserRole + 10
CAT_ROLE_KEY = Qt.UserRole + 11
CAT_ROLE_LABEL = Qt.UserRole + 12
CAT_ROLE_COUNT = Qt.UserRole + 13
CAT_ROLE_EXPANDED = Qt.UserRole + 14

QSS = f"""
QWidget {{ background: #121214; color: #e6e2d8; font-size: 10pt; }}
QMainWindow, QDialog {{ background: #0d0d0f; }}
QGroupBox {{ border: 1px solid #2c2c33; border-radius: 10px; margin-top: 14px; padding: 12px 10px 10px; background: #151518; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {GOLD2}; font-weight: 600; }}
QFrame#divider {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #151518, stop:0.2 #4a3d20, stop:0.5 {GOLD}, stop:0.8 #4a3d20, stop:1 #151518); max-height: 1px; min-height: 1px; border: none; }}
QFrame#slot {{ background: #1c1c20; border: 1px solid #2c2c33; border-radius: 8px; }}
QFrame#curse {{ border-left: 2px solid #7a3434; background: #1c1c20; padding-left: 6px; }}
QFrame#relicCard {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1b1812, stop:1 #121216); border: 1px solid #4a3d20; border-radius: 8px; padding: 8px 10px; }}
QLabel {{ background: transparent; }}
QLabel#slotTitle {{ color: {GOLD}; font-weight: 600; }}
QLabel#dim, QLabel#hint {{ color: {DIM}; }}
QLabel#badgeOk {{ background: #132214; color: {OK}; border: 1px solid #2f5f31; border-radius: 9px; padding: 2px 9px; font-weight: 600; font-size: 9pt; }}
QLabel#badgeBad {{ background: #2a1212; color: {BAD}; border: 1px solid #7a3434; border-radius: 9px; padding: 2px 9px; font-weight: 600; font-size: 9pt; }}
QLabel#badgeWarn {{ background: #261e0f; color: {WARN}; border: 1px solid #6b5a2e; border-radius: 9px; padding: 2px 9px; font-weight: 600; font-size: 9pt; }}
QLabel#badgeDim {{ background: #1a1a1f; color: {DIM}; border: 1px solid #2c2c33; border-radius: 9px; padding: 2px 9px; font-size: 9pt; }}
QLabel#staleBanner {{ background: #261e0f; color: {WARN}; border: 1px solid #6b5a2e; border-radius: 6px; padding: 6px 10px; font-weight: 600; }}
QPushButton {{ background: #1c1c20; border: 1px solid #2c2c33; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover:!disabled {{ border-color: {GOLD}; background: #222024; }}
QPushButton:disabled {{ color: #55534e; border-color: #222227; }}
QPushButton#primary {{ background: #3a2f17; border-color: {GOLD}; color: {GOLD2}; font-weight: 600; }}
QPushButton#primary:hover:!disabled {{ background: #4a3b1d; border-color: {GOLD2}; }}
QPushButton#primary:disabled {{ background: #1c1c20; border-color: #2c2c33; color: #55534e; font-weight: normal; }}
QPushButton#ghost {{ background: transparent; border-color: #2c2c33; }}
QPushButton#ghost:hover:!disabled {{ border-color: {GOLD}; background: #1c1c20; }}
QPushButton#iconBtn {{ background: #17171b; border: 1px solid #2c2c33; border-radius: 5px; padding: 3px 6px; min-width: 28px; max-width: 32px; }}
QPushButton#iconBtn:hover:!disabled {{ border-color: {GOLD}; color: {GOLD2}; }}
QPushButton#pick {{ text-align: left; background: #0f0f12; padding: 7px 10px; border: 1px solid #2c2c33; border-radius: 6px; }}
QPushButton#pick[empty="true"] {{ color: {DIM}; }}
QPushButton#pick:hover:!disabled {{ border-color: {GOLD}; }}
QPushButton#modeLeft {{ border-top-right-radius: 0; border-bottom-right-radius: 0; padding: 6px 14px; }}
QPushButton#modeRight {{ border-top-left-radius: 0; border-bottom-left-radius: 0; margin-left: -1px; padding: 6px 14px; }}
QPushButton#modeLeft:checked, QPushButton#modeRight:checked, QPushButton#filterChip:checked {{ background: #3a2f17; border-color: {GOLD}; color: {GOLD2}; font-weight: 600; }}
QPushButton#filterChip {{ padding: 4px 10px; border-radius: 12px; font-size: 9pt; }}
QPushButton#filterChip[pool="a"]:checked {{ background: #331818; border-color: #b54f47; color: #f0a8a0; }}
QFrame#pickerFilterCard {{ background: #151518; border: 1px solid #2c2c33; border-radius: 10px; }}
QLineEdit#pickerSearch {{ padding: 8px 12px; font-size: 10.5pt; border-radius: 7px; }}
QLabel#filterLabel {{ color: {DIM}; font-size: 9pt; font-weight: 600; }}
QComboBox#filterCombo[active="true"] {{ border-color: {GOLD}; color: {GOLD2}; }}
QPushButton#resetFilterBtn {{ background: transparent; border: 1px solid #4a3d20; color: {GOLD}; border-radius: 11px; padding: 3px 10px; font-size: 9pt; }}
QPushButton#resetFilterBtn:hover:!disabled {{ background: #2a2416; border-color: {GOLD2}; color: {GOLD2}; }}
QPushButton#colorChip {{ padding: 3px 6px; border-radius: 11px; }}
QPushButton#colorChip:!checked {{ background: transparent; border-color: #222227; }}
QPushButton#pick[empty="false"] {{ color: {GOLD2}; font-weight: 600; }}
QFrame#libBox {{ background: #151518; border: 1px solid #2c2c33; border-radius: 10px; }}
QFrame#roBar {{ background: #17202b; border: 1px solid #2b3d52; border-radius: 6px; padding: 5px 8px; }}
QFrame#catSidebar {{ background: #121215; border: 1px solid #2c2c33; border-radius: 8px; }}
QListWidget#catList {{ background: transparent; border: none; padding: 4px; outline: 0; }}
QListWidget#catList::item {{ padding: 0; border: none; }}
QLineEdit, QComboBox, QListWidget, QTextBrowser {{ background: #0f0f12; border: 1px solid #2c2c33; border-radius: 6px; padding: 5px 8px; }}
QLineEdit:focus, QComboBox:focus, QListWidget:focus {{ border-color: {GOLD}; }}
QComboBox {{ padding-right: 22px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right; width: 20px; border-left: 1px solid #26262c; background: #17171b; border-top-right-radius: 5px; border-bottom-right-radius: 5px; }}
QComboBox::down-arrow {{ width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid {GOLD}; }}
QComboBox QAbstractItemView {{ background: #101013; color: #e6e2d8; border: 1px solid {GOLD}; selection-background-color: #2a2416; selection-color: {GOLD2}; outline: 0; padding: 3px; }}
QListWidget::item {{ padding: 6px; border-bottom: 1px solid #1d1d22; }}
QListWidget::item:selected {{ background: #2a2416; color: #e6e2d8; }}
QListWidget::item:disabled {{ color: #5a5750; }}
QWidget#row {{ background: transparent; }}
QCheckBox {{ background: transparent; spacing: 6px; }}
QTabWidget::pane {{ border: 1px solid #2c2c33; border-radius: 8px; border-top-left-radius: 0; background: #151518; padding: 4px; top: -1px; }}
QTabBar::tab {{ background: #111114; color: {DIM}; border: 1px solid #2c2c33; border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px; padding: 7px 16px; margin-right: 3px; }}
QTabBar::tab:hover:!selected {{ color: #e6e2d8; background: #19191d; }}
QTabBar::tab:selected {{ background: #151518; color: {GOLD2}; border-color: {GOLD}; border-top: 2px solid {GOLD}; font-weight: 600; }}
QSplitter::handle {{ background: #1e1e24; }}
QSplitter::handle:hover {{ background: {GOLD}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: #0d0d10; width: 9px; margin: 2px; border-radius: 4px; }}
QScrollBar::handle:vertical {{ background: #2c2c35; min-height: 28px; border-radius: 4px; }}
QScrollBar::handle:vertical:hover {{ background: {GOLD}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ height: 0; background: none; }}
QScrollBar:horizontal {{ background: #0d0d10; height: 9px; margin: 2px; border-radius: 4px; }}
QScrollBar::handle:horizontal {{ background: #2c2c35; min-width: 28px; border-radius: 4px; }}
QScrollBar::handle:horizontal:hover {{ background: {GOLD}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal, QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ width: 0; background: none; }}
"""


class NightreignStyle(QProxyStyle):
    """Fusion proxy style that draws crisp dark-gold checkmarks on QCheckBox indicators."""

    def __init__(self):
        super().__init__("Fusion")

    def drawPrimitive(self, elem, opt, painter, widget=None):
        if elem == QStyle.PE_IndicatorCheckBox:
            painter.save()
            painter.setRenderHint(QPainter.Antialiasing, True)
            r = opt.rect.adjusted(1, 1, -1, -1)
            checked = bool(opt.state & QStyle.State_On)
            hovered = bool(opt.state & QStyle.State_MouseOver)
            enabled = bool(opt.state & QStyle.State_Enabled)
            border = GOLD2 if (hovered and enabled) else (GOLD if (checked and enabled) else ("#4a4842" if not enabled else "#6a665c"))
            fill = GOLD if (checked and enabled) else ("#6b5a2e" if checked else "#0f0f12")
            painter.setPen(QPen(QColor(border), 1.2))
            painter.setBrush(QColor(fill))
            painter.drawRoundedRect(r, 3, 3)
            if checked:
                from PySide6.QtCore import QPointF
                pen = QPen(QColor("#0d0d0f"), 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                painter.setPen(pen)
                w, h = r.width(), r.height()
                x0, y0 = r.left(), r.top()
                poly = QPolygonF()
                poly.append(QPointF(x0 + w * 0.22, y0 + h * 0.52))
                poly.append(QPointF(x0 + w * 0.43, y0 + h * 0.74))
                poly.append(QPointF(x0 + w * 0.80, y0 + h * 0.26))
                painter.drawPolyline(poly)
            painter.restore()
            return
        super().drawPrimitive(elem, opt, painter, widget)


def scrollable(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidget(widget)
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return area


def _repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


# ---------------------------------------------------------------------------- worker
class _Signals(QObject):
    done = Signal(object)          # (task, ok: bool, result-or-message)


class Task(QRunnable):
    """Runs fn(*args) on the thread pool. The result is delivered through `sig.done`, which is connected to a
    slot of the main window (a QObject owned by the GUI thread), so Qt queues it back to the GUI thread."""

    def __init__(self, fn, args, on_ok, button, orig_text: str = ""):
        super().__init__()
        self.setAutoDelete(False)
        self.fn, self.args, self.on_ok, self.button = fn, args, on_ok, button
        self.orig_text = orig_text
        self.sig = _Signals()

    def run(self):
        try:
            self.sig.done.emit((self, True, self.fn(*self.args)))
        except ServiceError as e:
            self.sig.done.emit((self, False, str(e)))
        except Exception as e:  # noqa: BLE001
            self.sig.done.emit((self, False, f"{type(e).__name__}: {e}"))


# ---------------------------------------------------------------------------- picker dialog
TAG_COLORS = {
    "a": ("#7a3434", "#2a1414", "#e89a91"),
    "new": ("#34567a", "#132030", BLUE),
    "hero": ("#6b5a2e", "#261f10", GOLD),
    "bc": ("#2c2c33", "#1a1a1f", DIM),
}


class CategoryItemDelegate(QStyledItemDelegate):
    """Renders category headers, collapsible group headers, and category items with count pills."""

    def sizeHint(self, option, index):
        kind = index.data(CAT_ROLE_KIND) or "cat"
        h = 26 if kind == "header" else (30 if kind == "collapsible" else 28)
        return QSize(max(120, option.rect.width()), h)

    def paint(self, painter, option, index):
        kind = index.data(CAT_ROLE_KIND) or "cat"
        label = index.data(CAT_ROLE_LABEL) or ""
        count = index.data(CAT_ROLE_COUNT)
        expanded = bool(index.data(CAT_ROLE_EXPANDED))
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        r = option.rect

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        if kind == "header":
            f_hdr = QFont(option.font)
            f_hdr.setPointSizeF(max(7.8, f_hdr.pointSizeF() - 1.5))
            f_hdr.setBold(True)
            painter.setFont(f_hdr)
            painter.setPen(QColor(GOLD))
            painter.drawText(r.adjusted(10, 5, -10, -2), Qt.AlignVCenter | Qt.AlignLeft, label)
            painter.setPen(QColor("#23232a"))
            painter.drawLine(r.left() + 8, r.bottom(), r.right() - 8, r.bottom())
            painter.restore()
            return

        if kind == "collapsible":
            if hovered:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#1b1914"))
                painter.drawRoundedRect(r.adjusted(2, 1, -2, -1), 5, 5)
            f_hdr = QFont(option.font)
            f_hdr.setPointSizeF(max(8.0, f_hdr.pointSizeF() - 0.8))
            f_hdr.setBold(True)
            f_cnt = QFont(option.font)
            f_cnt.setPointSizeF(max(7.5, f_cnt.pointSizeF() - 1.8))
            fm_cnt = QFontMetrics(f_cnt)
            pill_w = 0
            if count is not None:
                cnt_text = str(count)
                pill_w = max(24, fm_cnt.horizontalAdvance(cnt_text) + 12)
                pill_rect = QRect(r.right() - pill_w - 8, r.top() + (r.height() - 18) // 2, pill_w, 18)
                painter.setPen(QPen(QColor("#2c2c33"), 1))
                painter.setBrush(QColor("#1a1a1f"))
                painter.drawRoundedRect(pill_rect, 9, 9)
                painter.setFont(f_cnt)
                painter.setPen(QColor(DIM))
                painter.drawText(pill_rect, Qt.AlignCenter, cnt_text)
            painter.setFont(f_hdr)
            painter.setPen(QColor(GOLD2 if hovered else GOLD))
            chevron = "▾" if expanded else "▸"
            text_w = max(40, r.width() - (pill_w + 26 if pill_w else 18))
            txt = QFontMetrics(f_hdr).elidedText(f"{chevron} {label}", Qt.ElideRight, text_w)
            painter.drawText(r.adjusted(8, 0, -(pill_w + 14) if pill_w else -8, 0), Qt.AlignVCenter | Qt.AlignLeft, txt)
            painter.restore()
            return

        if count == 0 and not selected:
            painter.setOpacity(0.40)

        if selected:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#2a2416"))
            painter.drawRoundedRect(r.adjusted(2, 1, -2, -1), 5, 5)
            painter.fillRect(QRect(r.left() + 2, r.top() + 4, 3, r.height() - 8), QColor(GOLD))
        elif hovered:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#1b1914"))
            painter.drawRoundedRect(r.adjusted(2, 1, -2, -1), 5, 5)

        f_main = QFont(option.font)
        f_main.setPointSizeF(max(8.5, f_main.pointSizeF() - 0.5))
        if selected:
            f_main.setBold(True)
        f_cnt = QFont(option.font)
        f_cnt.setPointSizeF(max(7.5, f_cnt.pointSizeF() - 1.8))
        fm_cnt = QFontMetrics(f_cnt)

        pill_w = 0
        if count is not None:
            cnt_text = str(count)
            pill_w = max(24, fm_cnt.horizontalAdvance(cnt_text) + 12)
            pill_rect = QRect(r.right() - pill_w - 8, r.top() + (r.height() - 18) // 2, pill_w, 18)
            painter.setPen(QPen(QColor("#6b5a2e" if selected else "#2c2c33"), 1))
            painter.setBrush(QColor("#3a2f17" if selected else "#1a1a1f"))
            painter.drawRoundedRect(pill_rect, 9, 9)
            painter.setFont(f_cnt)
            painter.setPen(QColor(GOLD2 if selected else DIM))
            painter.drawText(pill_rect, Qt.AlignCenter, cnt_text)

        painter.setFont(f_main)
        painter.setPen(QColor(GOLD2 if selected else "#e6e2d8"))
        left_pad = 12
        right_pad = (pill_w + 14) if pill_w else 8
        text_rect = QRect(r.left() + left_pad, r.top(), max(40, r.width() - left_pad - right_pad), r.height())
        elided = QFontMetrics(f_main).elidedText(label, Qt.ElideRight, text_rect.width())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)
        painter.restore()


class EffectItemDelegate(QStyledItemDelegate):
    """Renders effect name, right-aligned colored pool/hero badges, and muted secondary metadata."""

    PAD_X = 10
    PAD_Y = 7

    def _layout_metrics(self, option, index):
        avail = max(320, option.rect.width() - self.PAD_X * 2) if option.rect.width() > 0 else 600
        f_main = QFont(option.font)
        f_sub = QFont(option.font)
        f_sub.setPointSizeF(max(8.0, f_main.pointSizeF() - 1.3))
        f_tag = QFont(option.font)
        f_tag.setPointSizeF(max(7.5, f_main.pointSizeF() - 1.8))

        name = index.data(ROLE_NAME) or ""
        sub = index.data(ROLE_SUB) or ""
        reason = index.data(ROLE_REASON) or ""
        tags = index.data(ROLE_TAGS) or []

        fm_tag = QFontMetrics(f_tag)
        tag_widths = [fm_tag.horizontalAdvance(lbl) + 12 for lbl, _ in tags]
        total_tags_w = sum(tag_widths) + max(0, len(tag_widths) - 1) * 5 if tag_widths else 0
        reserved_tag_w = min(total_tags_w + 10, avail // 2) if total_tags_w else 0
        name_w = max(140, avail - reserved_tag_w)
        fm_main = QFontMetrics(f_main)
        name_rect = fm_main.boundingRect(QRect(0, 0, name_w, 1000), Qt.TextWordWrap, name)

        fm_sub = QFontMetrics(f_sub)
        sub_rect = fm_sub.boundingRect(QRect(0, 0, avail, 1000), Qt.TextWordWrap, sub) if sub else QRect(0, 0, 0, 0)
        reason_pill_w = (fm_tag.horizontalAdvance(reason) + 14) if reason else 0
        reason_pill_h = (fm_tag.height() + 4) if reason else 0
        sub_w = fm_sub.horizontalAdvance(sub) if sub else 0
        reason_inline = bool(sub and reason and (sub_w + 10 + reason_pill_w <= avail))
        reason_rect = QRect(0, 0, min(avail, reason_pill_w), reason_pill_h)
        if reason and not reason_inline and reason_pill_w > avail:
            reason_rect = fm_tag.boundingRect(QRect(0, 0, avail - 12, 1000), Qt.TextWordWrap, reason)
            reason_rect.setHeight(reason_rect.height() + 4)
        return (avail, f_main, f_sub, f_tag, name, sub, reason, tags, tag_widths, total_tags_w,
                name_w, name_rect, sub_rect, reason_pill_w, reason_pill_h, reason_inline, reason_rect)

    def sizeHint(self, option, index):
        (_, _, _, _, _, sub, reason, _, _, _, _, name_rect, sub_rect,
         _, reason_pill_h, reason_inline, reason_rect) = self._layout_metrics(option, index)
        sub_h = sub_rect.height() if sub else 0
        if reason:
            if reason_inline:
                sub_h = max(sub_h, reason_pill_h)
            elif sub:
                sub_h = sub_h + 4 + reason_rect.height()
            else:
                sub_h = reason_rect.height()
        h = self.PAD_Y * 2 + max(20, name_rect.height()) + (4 + sub_h if sub_h > 0 else 0)
        return QSize(option.rect.width(), h)

    def paint(self, painter, option, index):
        (avail, f_main, f_sub, f_tag, name, sub, reason, tags, tag_widths, total_tags_w,
         name_w, name_rect, sub_rect, reason_pill_w, reason_pill_h, reason_inline, reason_rect) = self._layout_metrics(option, index)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        r = option.rect
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        disabled = not bool(index.flags() & Qt.ItemIsEnabled)

        if selected:
            painter.fillRect(r, QColor("#2a2416"))
            painter.fillRect(QRect(r.left(), r.top(), 3, r.height()), QColor(GOLD))
        elif hovered and not disabled:
            painter.fillRect(r, QColor("#1b1914"))
        else:
            painter.fillRect(r, QColor("#0f0f12"))

        painter.setPen(QColor("#1d1d22"))
        painter.drawLine(r.left(), r.bottom(), r.right(), r.bottom())

        if disabled:
            painter.setOpacity(0.45)

        x = r.left() + self.PAD_X
        y = r.top() + self.PAD_Y

        painter.setFont(f_main)
        painter.setPen(QColor(GOLD2 if selected else "#e6e2d8"))
        draw_name_rect = QRect(x, y, name_w, name_rect.height())
        painter.drawText(draw_name_rect, Qt.TextWordWrap, name)

        # Draw tags right-aligned on the first line so wrapped names never collide with badges
        if tags:
            tx = max(x + name_w + 8, r.right() - self.PAD_X - total_tags_w)
            ty = y + 2
            painter.setFont(f_tag)
            fm_tag = QFontMetrics(f_tag)
            th = fm_tag.height() + 4
            for (lbl, kind), tw in zip(tags, tag_widths):
                if tx + tw > r.right() - self.PAD_X + 1:
                    break
                bdr, bg, fg = TAG_COLORS.get(kind, TAG_COLORS["bc"])
                tr = QRect(tx, ty, tw, th)
                painter.setPen(QPen(QColor(bdr), 1))
                painter.setBrush(QColor(bg))
                painter.drawRoundedRect(tr, 4, 4)
                painter.setPen(QColor(fg))
                painter.drawText(tr, Qt.AlignCenter, lbl)
                tx += tw + 5

        if sub or reason:
            sy = y + max(20, name_rect.height()) + 4
            painter.setFont(f_sub)
            fm_sub = QFontMetrics(f_sub)
            if sub:
                painter.setPen(QColor(DIM))
                painter.drawText(QRect(x, sy, avail, sub_rect.height() + 4), Qt.TextWordWrap, sub)
            if reason:
                if reason_inline:
                    px = x + fm_sub.horizontalAdvance(sub) + 10
                    py = sy + max(0, (sub_rect.height() - reason_pill_h) // 2)
                else:
                    px = x
                    py = sy + (sub_rect.height() + 4 if sub else 0)
                pw = min(avail, reason_pill_w)
                ph = reason_rect.height()
                pr = QRect(px, py, pw, ph)
                bdr, bg, fg = TAG_COLORS["a"]
                painter.setFont(f_tag)
                painter.setPen(QPen(QColor(bdr), 1))
                painter.setBrush(QColor(bg))
                painter.drawRoundedRect(pr, 4, 4)
                painter.setPen(QColor(fg))
                flags = Qt.AlignCenter if reason_pill_w <= avail else (Qt.AlignVCenter | Qt.AlignLeft | Qt.TextWordWrap)
                painter.drawText(pr.adjusted(6, 0, -6, 0), flags, reason)

        painter.restore()


def hero_match(e: dict, hero: str) -> bool:
    """Nightfarer filter: "" = all, "_common" = effects every Nightfarer can roll, else that Nightfarer's effects."""
    if not hero:
        return True
    if hero == "_common":
        return not 0 < len(e["heroes"]) < 10
    return len(e["heroes"]) < 10 and hero in e["heroes"]


class EffectPicker(QDialog):
    def __init__(self, parent, title: str, rows: list[tuple[dict, str, list[tuple[str, str]]]], name_of,
                 show_pool_filter: bool = False, hero: str | None = None):
        """hero: initial Nightfarer filter; None hides the Nightfarer filter (curse picker). The final choice is
        in `self.hero` so the caller can keep it for the next picker."""
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(880, 620)
        self.setMinimumSize(700, 480)
        self.rows, self.name_of, self.chosen = rows, name_of, None
        self.pool_filter = "all"
        self.hero = hero or ""
        self.cat = ""
        self._weapons_expanded = False
        self._cat_items: dict[str, QListWidgetItem] = {}
        self._weapon_items: list[QListWidgetItem] = []
        self._weapon_header: QListWidgetItem | None = None

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        filter_card = QFrame(objectName="pickerFilterCard")
        fc_lay = QVBoxLayout(filter_card)
        fc_lay.setContentsMargins(10, 10, 10, 10)
        fc_lay.setSpacing(8)

        self.search = QLineEdit(
            objectName="pickerSearch",
            placeholderText=t("搜尋名稱、英文、ID 或空白分隔多關鍵字…（↑↓ 選擇，Enter 確定）"),
        )
        self.search.setClearButtonEnabled(True)
        fc_lay.addWidget(self.search)

        meta_bar = QHBoxLayout()
        meta_bar.setSpacing(8)
        hero_lbl = QLabel(t("角色"), objectName="filterLabel")
        hero_lbl.setVisible(hero is not None)
        meta_bar.addWidget(hero_lbl)
        self.cmb_hero = QComboBox(objectName="filterCombo")
        self.cmb_hero.addItem(t("全部角色"), "")
        self.cmb_hero.addItem(t("通用詞條"), "_common")
        for en, _zh in HEROES:
            self.cmb_hero.addItem(t("【{hero}】專屬", hero=hero_name(en)), en)
        self.cmb_hero.setCurrentIndex(max(0, self.cmb_hero.findData(self.hero)))
        self.cmb_hero.setProperty("active", bool(self.hero))
        _repolish(self.cmb_hero)
        self.cmb_hero.currentIndexChanged.connect(self._hero_changed)
        self.cmb_hero.setVisible(hero is not None)
        meta_bar.addWidget(self.cmb_hero)

        self._filter_btns: list[tuple[str, QPushButton]] = []
        if show_pool_filter:
            meta_bar.addWidget(QLabel(t("詞條池"), objectName="filterLabel"))
            for key, label in (("all", t("全部")), ("a", t("A池·需詛咒")), ("bc", t("B/C池"))):
                btn = QPushButton(label, objectName="filterChip", checkable=True, checked=(key == "all"))
                btn.setProperty("pool", key)
                btn.clicked.connect(lambda _=False, k=key: self._set_pool_filter(k))
                meta_bar.addWidget(btn)
                self._filter_btns.append((key, btn))

        meta_bar.addStretch()
        self.b_reset = QPushButton(t("重設篩選"), objectName="resetFilterBtn")
        self.b_reset.clicked.connect(self._reset_filters)
        self.b_reset.setVisible(False)
        meta_bar.addWidget(self.b_reset)
        self.count_lbl = QLabel(objectName="badgeDim")
        meta_bar.addWidget(self.count_lbl)
        fc_lay.addLayout(meta_bar)
        lay.addWidget(filter_card)

        body = QHBoxLayout()
        body.setSpacing(10)

        sidebar = QFrame(objectName="catSidebar")
        sidebar.setFixedWidth(232)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(0, 0, 0, 0)
        self.cat_list = QListWidget(objectName="catList")
        self.cat_list.setItemDelegate(CategoryItemDelegate(self.cat_list))
        self.cat_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cat_list.setMouseTracking(True)
        self._build_category_sidebar()
        self.cat_list.itemClicked.connect(self._on_cat_clicked)
        self.cat_list.currentItemChanged.connect(self._on_cat_current_changed)
        sb_lay.addWidget(self.cat_list)
        body.addWidget(sidebar, 0)

        self.list = QListWidget()
        self.list.setItemDelegate(EffectItemDelegate(self.list))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setMouseTracking(True)
        body.addWidget(self.list, 1)
        lay.addLayout(body, 1)

        foot = QHBoxLayout()
        foot.addWidget(QLabel(t("↑↓ 移動　Enter 選擇　Esc 取消"), objectName="dim"))
        foot.addStretch()
        b_cancel = QPushButton(t("取消"))
        b_ok = QPushButton(t("確定"), objectName="primary")
        b_cancel.clicked.connect(self.reject)
        b_ok.clicked.connect(lambda: self.accept_item(self.list.currentItem()))
        foot.addWidget(b_cancel)
        foot.addWidget(b_ok)
        lay.addLayout(foot)

        self.search.textChanged.connect(self.refill)
        self.list.itemActivated.connect(self.accept_item)
        self.search.returnPressed.connect(lambda: self.accept_item(self.list.currentItem()))
        self.search.installEventFilter(self)
        self.refill()

    def _build_category_sidebar(self):
        self.cat_list.clear()
        self._cat_items.clear()
        self._weapon_items.clear()
        self._weapon_header = None

        all_it = QListWidgetItem()
        all_it.setData(CAT_ROLE_KIND, "cat")
        all_it.setData(CAT_ROLE_KEY, "")
        all_it.setData(CAT_ROLE_LABEL, t("全部分類"))
        all_it.setData(CAT_ROLE_COUNT, len(self.rows))
        self.cat_list.addItem(all_it)
        self._cat_items[""] = all_it

        present = {k for e, _, _ in self.rows for k in e.get("categories", ())}
        for group, items in CATEGORY_GROUPS:
            visible_items = [(k, label) for k, label in items if k in present]
            if not visible_items:
                continue
            is_weapons = all(k.startswith("weapon:") for k, _ in visible_items)
            if is_weapons:
                hdr = QListWidgetItem()
                hdr.setData(CAT_ROLE_KIND, "collapsible")
                hdr.setData(CAT_ROLE_KEY, None)
                hdr.setData(CAT_ROLE_LABEL, t(group))
                hdr.setData(CAT_ROLE_COUNT, 0)
                hdr.setData(CAT_ROLE_EXPANDED, self._weapons_expanded)
                hdr.setFlags(hdr.flags() & ~Qt.ItemIsSelectable)
                self.cat_list.addItem(hdr)
                self._weapon_header = hdr
                for key, label in visible_items:
                    it = QListWidgetItem()
                    it.setData(CAT_ROLE_KIND, "cat")
                    it.setData(CAT_ROLE_KEY, key)
                    it.setData(CAT_ROLE_LABEL, t(label))
                    it.setData(CAT_ROLE_COUNT, 0)
                    self.cat_list.addItem(it)
                    it.setHidden(not self._weapons_expanded)
                    self._cat_items[key] = it
                    self._weapon_items.append(it)
            else:
                hdr = QListWidgetItem()
                hdr.setData(CAT_ROLE_KIND, "header")
                hdr.setData(CAT_ROLE_KEY, None)
                hdr.setData(CAT_ROLE_LABEL, t(group))
                hdr.setFlags(hdr.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsSelectable)
                self.cat_list.addItem(hdr)
                for key, label in visible_items:
                    it = QListWidgetItem()
                    it.setData(CAT_ROLE_KIND, "cat")
                    it.setData(CAT_ROLE_KEY, key)
                    it.setData(CAT_ROLE_LABEL, t(label))
                    it.setData(CAT_ROLE_COUNT, 0)
                    self.cat_list.addItem(it)
                    self._cat_items[key] = it

        self.cat_list.blockSignals(True)
        self.cat_list.setCurrentItem(all_it)
        self.cat_list.blockSignals(False)

    def _toggle_weapons(self):
        self._weapons_expanded = not self._weapons_expanded
        if self._weapon_header is not None:
            self._weapon_header.setData(CAT_ROLE_EXPANDED, self._weapons_expanded)
        for it in self._weapon_items:
            it.setHidden(not self._weapons_expanded)
        self.cat_list.blockSignals(True)
        active_it = self._cat_items.get(self.cat) or self._cat_items.get("")
        if active_it is not None:
            self.cat_list.setCurrentItem(active_it)
        self.cat_list.blockSignals(False)
        self.cat_list.viewport().update()

    def _on_cat_clicked(self, item: QListWidgetItem):
        kind = item.data(CAT_ROLE_KIND)
        if kind == "collapsible":
            self._toggle_weapons()
        elif kind == "cat":
            key = item.data(CAT_ROLE_KEY) or ""
            if key != self.cat:
                self.set_category(key)

    def _on_cat_current_changed(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None):
        if cur is not None and cur.data(CAT_ROLE_KIND) == "cat":
            key = cur.data(CAT_ROLE_KEY) or ""
            if key != self.cat:
                self.cat = key
                self.refill()

    def set_category(self, key: str):
        self.cat = key
        if key.startswith("weapon:") and not self._weapons_expanded:
            self._weapons_expanded = True
            if self._weapon_header is not None:
                self._weapon_header.setData(CAT_ROLE_EXPANDED, True)
            for it in self._weapon_items:
                it.setHidden(False)
        it = self._cat_items.get(key) or self._cat_items.get("")
        if it is not None:
            self.cat_list.blockSignals(True)
            self.cat_list.setCurrentItem(it)
            self.cat_list.blockSignals(False)
        self.refill()

    def _reset_filters(self):
        self.search.blockSignals(True)
        self.search.setText("")
        self.search.blockSignals(False)
        self.cmb_hero.blockSignals(True)
        self.cmb_hero.setCurrentIndex(0)
        self.cmb_hero.blockSignals(False)
        self.hero = ""
        self.cmb_hero.setProperty("active", False)
        _repolish(self.cmb_hero)
        self.pool_filter = "all"
        for k, b in self._filter_btns:
            b.setChecked(k == "all")
        self.set_category("")
        self.search.setFocus()

    def _set_pool_filter(self, key: str):
        self.pool_filter = key
        for k, b in self._filter_btns:
            b.setChecked(k == key)
        self.refill()

    def _hero_changed(self):
        self.hero = self.cmb_hero.currentData()
        self.cmb_hero.setProperty("active", bool(self.hero))
        _repolish(self.cmb_hero)
        self.refill()

    def _base_match(self, e: dict) -> bool:
        """Nightfarer + pool filters (everything except the category and the search text)."""
        if self.pool_filter == "a" and not e.get("needsCurse"):
            return False
        if self.pool_filter == "bc" and e.get("needsCurse"):
            return False
        return hero_match(e, self.hero)

    def _update_cat_counts(self):
        """Category counts follow the Nightfarer / pool filters, so the two filters can be combined at a glance."""
        base = [e for e, _, _ in self.rows if self._base_match(e)]
        for key, it in self._cat_items.items():
            if key == "":
                it.setData(CAT_ROLE_COUNT, len(base))
            else:
                it.setData(CAT_ROLE_COUNT, sum(1 for e in base if key in e.get("categories", ())))
        if self._weapon_header is not None:
            w_cnt = sum(1 for e in base if any(k.startswith("weapon:") for k in e.get("categories", ())))
            self._weapon_header.setData(CAT_ROLE_COUNT, w_cnt)
        self.cat_list.viewport().update()

    def eventFilter(self, obj, ev):          # arrow keys in the search box move the list selection
        if obj is self.search and ev.type() == QEvent.KeyPress and ev.key() in (Qt.Key_Up, Qt.Key_Down):
            self.list.keyPressEvent(ev)
            return True
        return super().eventFilter(obj, ev)

    def refill(self):
        tokens = self.search.text().strip().lower().split()
        cat = self.cat
        self._update_cat_counts()
        has_active = bool(tokens or self.hero or cat or self.pool_filter != "all")
        self.b_reset.setVisible(has_active)
        self.list.clear()
        first = None
        shown = 0
        for e, reason, tags in self.rows:
            if cat and cat not in e.get("categories", ()):
                continue
            if not self._base_match(e):
                continue
            if tokens:
                hay = " ".join(str(x).lower() for x in (e["id"], e.get("name_zh_tw") or "", e.get("name_en") or "", e.get("name_zh_cn") or ""))
                if not all(tok in hay for tok in tokens):
                    continue
            shown += 1
            other = i18n.other_name_of(e)
            sub = f"#{e['id']}" + (f"   {other}" if other else "")
            it = QListWidgetItem()
            it.setData(ROLE_ID, e["id"])
            it.setData(ROLE_NAME, self.name_of(e))
            it.setData(ROLE_SUB, sub)
            it.setData(ROLE_TAGS, tags)
            it.setData(ROLE_REASON, reason)
            if reason:
                it.setFlags(it.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsSelectable)
                it.setToolTip(reason)
            elif first is None:
                first = it
            self.list.addItem(it)

        self.count_lbl.setText(t("共 {n} 條", n=shown))
        if shown == 0:
            empty_it = QListWidgetItem()
            empty_it.setData(ROLE_NAME, t("沒有符合的詞條"))
            empty_it.setData(ROLE_SUB, t("請嘗試其他關鍵字或切換篩選條件"))
            empty_it.setData(ROLE_TAGS, [])
            empty_it.setData(ROLE_REASON, "")
            empty_it.setFlags(empty_it.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsSelectable)
            self.list.addItem(empty_it)
        elif first:
            self.list.setCurrentItem(first)

    def accept_item(self, it):
        if it and (it.flags() & Qt.ItemIsEnabled) and it.data(ROLE_ID) is not None:
            self.chosen = it.data(ROLE_ID)
            self.accept()


# ---------------------------------------------------------------------------- slot widget
class SlotWidget(QFrame):
    def __init__(self, win: "MainWindow", i: int):
        super().__init__(objectName="slot")
        self.win, self.i = win, i
        g = QGridLayout(self)
        g.setContentsMargins(10, 7, 10, 7)
        g.setVerticalSpacing(5)
        self.title = QLabel(objectName="slotTitle")
        self.info = QLabel(objectName="dim")
        self.up = QPushButton("↑", objectName="iconBtn")
        self.down = QPushButton("↓", objectName="iconBtn")
        self.up.setToolTip(t("往上移（提高優先順序）"))
        self.down.setToolTip(t("往下移（降低優先順序）"))
        self.up.clicked.connect(lambda: win.swap(i, i - 1))
        self.down.clicked.connect(lambda: win.swap(i, i + 1))
        self.pick = QPushButton(objectName="pick")
        self.pick.clicked.connect(lambda: win.open_picker(i, curse=False))
        self.clear = QPushButton("✕", objectName="iconBtn")
        self.clear.setToolTip(t("清除"))
        self.clear.clicked.connect(lambda: win.set_slot(i, None))
        head = QHBoxLayout()
        head.addWidget(self.title)
        head.addSpacing(8)
        head.addWidget(self.info)
        head.addStretch()
        head.addWidget(self.up)
        head.addWidget(self.down)
        g.addLayout(head, 0, 0, 1, 2)
        g.addWidget(self.pick, 1, 0)
        g.addWidget(self.clear, 1, 1)
        self.curse_box = QFrame(objectName="curse")
        cl = QGridLayout(self.curse_box)
        cl.setContentsMargins(6, 4, 0, 2)
        cl.setVerticalSpacing(4)
        self.curse_lbl = lbl = QLabel()
        lbl.setWordWrap(True)
        lbl.setStyleSheet(f"color:{BAD}; font-size: 9pt;")
        self.curse_pick = QPushButton(objectName="pick")
        self.curse_pick.clicked.connect(lambda: win.open_picker(i, curse=True))
        self.curse_clear = QPushButton("✕", objectName="iconBtn")
        self.curse_clear.setToolTip(t("清除"))
        self.curse_clear.clicked.connect(lambda: win.set_curse(i, None))
        cl.addWidget(lbl, 0, 0, 1, 2)
        cl.addWidget(self.curse_pick, 1, 0)
        cl.addWidget(self.curse_clear, 1, 1)
        g.addWidget(self.curse_box, 2, 0, 1, 2)

    def refresh(self):
        w, i = self.win, self.i
        self.title.setText(f"e{i + 1}" if w.mode == "normal" else t("詞條 {n}", n=i + 1))
        self.info.setText(slot_info(w.mode, i))
        self.up.setEnabled(i > 0)
        self.down.setEnabled(i < 2)
        eid = w.slots[i]
        self.pick.setText(f"{w.name_of(w.idx[eid])}   #{eid}" if eid is not None else t("選擇{title}…", title=self.title.text()) + " ▾")
        self.pick.setProperty("empty", eid is None)
        _repolish(self.pick)
        self.clear.setEnabled(eid is not None)
        # empty slots only offer a curse once something is chosen (keeps the empty deep form uncluttered)
        self.curse_box.setVisible(w.curse_allowed(i) and (eid is not None or w.curses[i] is not None
                                                          or any(x is not None for x in w.slots)))
        self.curse_lbl.setText(t("此詞條必定附帶 1 條負面詞條（可指定，留空＝隨機）") if eid is not None else
                               t("空槽也可只指定負面詞條：它會配在遊戲隨機抽到的 A 池詞條上（可留空）"))
        cid = w.curses[i]
        self.curse_pick.setText(f"{w.name_of(w.idx[cid])}   #{cid}" if cid is not None else t("選擇負面詞條（可留空）…") + " ▾")
        self.curse_pick.setProperty("empty", cid is None)
        _repolish(self.curse_pick)
        self.curse_clear.setEnabled(cid is not None)


# ---------------------------------------------------------------------------- main window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        from . import __version__
        self.version = __version__
        self.resize(1360, 820)
        self.svc = RelicService()
        self.data = self.svc.init()
        self.idx = self.svc.idx
        self.mode, self.dlc, self.hero = "normal", True, ""
        self.slots, self.curses = [None, None, None], [None, None, None]
        self.groups = {g: True for g in self.data["groups"]}
        self.presets: list[dict] = list(self.data["settings"].get("presets", []))
        self.check_res = None
        self.audit_res: dict | None = None
        self.lib_slot: int | None = None            # character slot shown in the relic library
        self.cur_combo_id: str | None = None        # combination open in the library's editor
        self._last_sim: dict | None = None
        self.pool = QThreadPool.globalInstance()
        self.busy = False
        self._tasks: set[Task] = set()
        self._status_widgets: list[QWidget] = []
        self._build()
        self.render_backup(self.data["backup"])
        self.refresh_all()

    # ------------------------------------------------------------- layout
    def _build(self):
        self.setWindowTitle(t("NIGHTREIGN RELIC GACHA 黑夜君臨 遺物詞條抽選 v{version}", version=self.version))
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(8)

        # Header bar with global language selector on the right
        hdr = QHBoxLayout()
        self.b_library = QPushButton(t("☰ 遺物庫"), objectName="ghost", checkable=True)
        self.b_library.setFixedWidth(130)
        self.b_library.setToolTip(t("顯示／隱藏左側的遺物庫與遺物組合"))
        self.b_library.setChecked(bool(self.svc.settings.get("sidebarOpen", False)))
        self.b_library.toggled.connect(self._toggle_library)
        hdr.addWidget(self.b_library, 0, Qt.AlignVCenter)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel(f"<span style='color:{GOLD};letter-spacing:2px;font-size:9pt'>◆ NIGHTREIGN RELIC GACHA ◆　</span>"
                       f"<span style='color:{GOLD2};font-size:14pt;font-weight:600'>{t('黑夜君臨 遺物詞條抽選')}</span>")
        title.setAlignment(Qt.AlignCenter)
        sub = QLabel(t("選擇詞條 → 檢查合法性 → 寫入遊戲機率（即時或產生 regulation.bin）"), objectName="dim")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("font-size: 9pt;")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        hdr.addLayout(title_box, 1)

        self.cmb_lang = QComboBox()
        self.cmb_lang.setFixedWidth(130)
        self.cmb_lang.setToolTip(t("介面語言（詞條名稱同步切換）"))
        for code, label in i18n.LANGUAGES.items():
            self.cmb_lang.addItem(label, code)
        self.cmb_lang.setCurrentIndex(self.cmb_lang.findData(self.lang))
        self.cmb_lang.currentIndexChanged.connect(self._lang_changed)
        hdr.addWidget(self.cmb_lang, 0, Qt.AlignVCenter)
        outer.addLayout(hdr)

        div = QFrame(objectName="divider")
        div.setFrameShape(QFrame.HLine)
        outer.addWidget(div)

        from .qt_library import LibraryPanel
        body = QSplitter(Qt.Horizontal)         # [collapsible relic library | selector + tabs]
        outer.addWidget(body, 1)
        self.library = LibraryPanel(self)
        body.addWidget(self.library)
        split = QSplitter(Qt.Vertical)
        body.addWidget(split)
        body.setCollapsible(0, False)
        body.setStretchFactor(1, 1)
        self.body_split = body
        self.library.setVisible(self.b_library.isChecked())
        body.setSizes([430, 1000])
        top = QSplitter(Qt.Horizontal)
        top.addWidget(self._build_picker())
        top.addWidget(scrollable(self._build_check()))
        top.setSizes([760, 600])
        split.addWidget(top)
        split.addWidget(self._build_apply())
        split.setSizes([500, 270])

        self.statusBar().showMessage(t("就緒"))
        for w in self._status_widgets:          # rebuilding after a language change: drop the old ones
            self.statusBar().removeWidget(w)
            w.deleteLater()
        b_disc = QPushButton(t("免責聲明"))
        b_disc.clicked.connect(lambda: show_disclaimer(self, self.svc, require=False))
        short = QLabel(self.svc.disclaimer()["short"], objectName="hint")
        self.statusBar().addPermanentWidget(short)
        self.statusBar().addPermanentWidget(b_disc)
        self._status_widgets = [short, b_disc]

    def _build_picker(self) -> QWidget:
        box = QGroupBox(t("詞條選擇"))
        v = QVBoxLayout(box)
        v.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(0)
        self.btn_normal = QPushButton(t("一般遺物"), objectName="modeLeft", checkable=True, checked=self.mode == "normal")
        self.btn_deep = QPushButton(t("深夜遺物"), objectName="modeRight", checkable=True, checked=self.mode == "deep")
        self.btn_normal.clicked.connect(lambda: self.set_mode("normal"))
        self.btn_deep.clicked.connect(lambda: self.set_mode("deep"))
        bar.addWidget(self.btn_normal)
        bar.addWidget(self.btn_deep)
        bar.addSpacing(12)
        self.cb_dlc = QCheckBox(t("已擁有 DLC"), checked=self.dlc)
        self.cb_dlc.toggled.connect(self._dlc_changed)
        bar.addWidget(self.cb_dlc)
        bar.addStretch()
        v.addLayout(bar)

        # Presets bar
        pbar = QHBoxLayout()
        pbar.setSpacing(6)
        pbar.addWidget(QLabel(t("常用配裝"), objectName="dim"))
        self.cmb_preset = QComboBox()
        self.cmb_preset.activated.connect(self._apply_preset)
        self.b_save_preset = QPushButton(t("儲存"), objectName="ghost")
        self.b_save_preset.setToolTip(t("將目前詞條儲存為常用配裝"))
        self.b_save_preset.clicked.connect(lambda: self._save_preset())
        self.b_del_preset = QPushButton(t("刪除"), objectName="ghost")
        self.b_del_preset.setToolTip(t("刪除目前選擇的常用配裝"))
        self.b_del_preset.clicked.connect(self._delete_preset)
        pbar.addWidget(self.cmb_preset, 1)
        pbar.addWidget(self.b_save_preset)
        pbar.addWidget(self.b_del_preset)
        v.addLayout(pbar)
        self._refresh_presets()

        slots_wrap = QWidget()
        sv = QVBoxLayout(slots_wrap)
        sv.setContentsMargins(0, 0, 4, 0)
        sv.setSpacing(8)
        self.slot_widgets = [SlotWidget(self, i) for i in range(3)]
        for s in self.slot_widgets:
            sv.addWidget(s)
        sv.addStretch()
        v.addWidget(scrollable(slots_wrap), 1)

        btns = QHBoxLayout()
        b1, b2 = QPushButton(t("⤨ 抽個合法組合"), objectName="ghost"), QPushButton(t("清除"), objectName="ghost")
        b1.clicked.connect(self.random_combo)
        b2.clicked.connect(self.clear_all)
        btns.addWidget(b1)
        btns.addWidget(b2)
        btns.addStretch()
        v.addLayout(btns)
        self.slot_hint = QLabel(objectName="hint", wordWrap=True)
        self.slot_hint.setStyleSheet("font-size: 9pt;")
        v.addWidget(self.slot_hint)
        return box

    def _build_check(self) -> QWidget:
        box = QGroupBox(t("合法性檢查"))
        v = QVBoxLayout(box)
        v.setSpacing(8)
        head = QHBoxLayout()
        self.verdict = QLabel(objectName="badgeDim")
        head.addWidget(self.verdict)
        head.addStretch()
        v.addLayout(head)

        self.checks = QLabel(wordWrap=True, textFormat=Qt.RichText)
        v.addWidget(self.checks)

        v.addWidget(QLabel(f"<b style='color:{GOLD}'>{t('遊戲中的排列順序')}</b>"))
        self.relic_card = QFrame(objectName="relicCard")
        rc_lay = QVBoxLayout(self.relic_card)
        rc_lay.setContentsMargins(8, 6, 8, 6)
        self.order = QLabel(wordWrap=True, textFormat=Qt.RichText)
        rc_lay.addWidget(self.order)
        v.addWidget(self.relic_card)

        v.addWidget(QLabel(f"<b style='color:{GOLD}'>{t('套用範圍')}</b>"))
        self.group_rows: dict[str, tuple[QCheckBox, QLabel, QWidget]] = {}
        for g, label in self.data["groups"].items():
            row = QWidget(objectName="row")
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            cb = QCheckBox(label, checked=self.groups[g])
            cb.toggled.connect(lambda on, g=g: self._group_toggled(g, on))
            st = QLabel(wordWrap=True)
            h.addWidget(cb)
            h.addWidget(st, 1)
            v.addWidget(row)
            self.group_rows[g] = (cb, st, row)
        v.addStretch()
        return box

    def _build_apply(self) -> QWidget:
        tabs = QTabWidget()
        # --- write tab
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(7)
        base_head = QHBoxLayout()
        base_head.addWidget(QLabel(t("原版 regulation.bin（基準）"), objectName="dim"))
        self.base_badge = QLabel()
        base_head.addWidget(self.base_badge)
        base_head.addStretch()
        v.addLayout(base_head)

        h = QHBoxLayout()
        self.ed_reg = QLineEdit(self.data["settings"].get("regulation", ""))
        self.ed_reg.setPlaceholderText(t(r"例：C:\Program Files (x86)\Steam\steamapps\common\ELDEN RING NIGHTREIGN\Game\regulation.bin"))
        b_browse, b_detect, self.b_load = QPushButton(t("瀏覽…"), objectName="ghost"), QPushButton(t("偵測"), objectName="ghost"), QPushButton(t("載入"))
        b_browse.clicked.connect(self._browse_reg)
        b_detect.clicked.connect(self._detect)
        self.b_load.clicked.connect(self._load_reg)
        for x in (self.ed_reg, b_browse, b_detect, self.b_load):
            h.addWidget(x, 1 if x is self.ed_reg else 0)
        v.addLayout(h)
        self.base_info = QLabel(self.svc.base_info or t("尚未載入。即時寫入與匯出需要原版 regulation.bin。"),
                                objectName="hint", wordWrap=True)
        v.addWidget(self.base_info)

        acts = QHBoxLayout()
        self.b_sim = QPushButton(t("▶ 模擬結果"))
        self.b_live = QPushButton(t("⚡ 寫入遊戲記憶體（即時）"), objectName="primary")
        self.b_restore = QPushButton(t("↺ 還原遊戲記憶體"))
        self.b_status = QPushButton(t("遊戲&&EAC狀態偵測"), objectName="ghost")
        self.b_sim.clicked.connect(self._simulate)
        self.b_live.clicked.connect(lambda: self._live("force"))
        self.b_restore.clicked.connect(lambda: self._live("restore"))
        self.b_status.clicked.connect(lambda: self._live("status"))
        for b in (self.b_sim, self.b_live, self.b_restore, self.b_status):
            acts.addWidget(b)
        acts.addStretch()
        v.addLayout(acts)
        self.live_hint = QLabel(objectName="hint", wordWrap=True)
        v.addWidget(self.live_hint)

        v.addWidget(QLabel(t("或另存修改後的 regulation.bin（給 me3 等 mod 載入器用）"), objectName="dim"))
        h = QHBoxLayout()
        self.ed_out = QLineEdit(self.data["settings"].get("out", ""))
        b_out, self.b_export = QPushButton(t("瀏覽…"), objectName="ghost"), QPushButton(t("💾 匯出"))
        b_out.clicked.connect(self._browse_out)
        self.b_export.clicked.connect(self._export)
        h.addWidget(self.ed_out, 1)
        h.addWidget(b_out)
        h.addWidget(self.b_export)
        v.addLayout(h)

        log_head = QHBoxLayout()
        log_head.addWidget(QLabel(t("操作紀錄"), objectName="dim"))
        log_head.addStretch()
        b_clear_log = QPushButton(t("清除紀錄"), objectName="ghost")
        b_clear_log.setStyleSheet("padding: 2px 8px; font-size: 9pt;")
        log_head.addWidget(b_clear_log)
        v.addLayout(log_head)

        self.log = QTextBrowser()
        self.log.setMinimumHeight(80)
        b_clear_log.clicked.connect(self.log.clear)
        v.addWidget(self.log, 1)
        tabs.addTab(scrollable(w), t("寫入"))

        # --- simulation tab
        self.sim_tab = QWidget()
        sv = QVBoxLayout(self.sim_tab)
        sv.setContentsMargins(6, 6, 6, 6)
        sv.setSpacing(6)
        self.sim_stale = QLabel(t("⚠ 詞條或設定已變更，以下為舊模擬結果，請重新按「模擬結果」"), objectName="staleBanner")
        self.sim_stale.setVisible(False)
        sv.addWidget(self.sim_stale)
        self.sim = QTextBrowser()
        self.sim.setHtml(f"<p style='color:{DIM}'>{t('按「模擬結果」查看每種遺物會抽出什麼。')}</p>")
        sv.addWidget(self.sim, 1)
        tabs.addTab(self.sim_tab, t("模擬結果"))

        # --- save audit tab (read-only)
        a = QWidget()
        av = QVBoxLayout(a)
        av.setContentsMargins(6, 6, 6, 6)
        av.setSpacing(6)
        ah = QHBoxLayout()
        self.cmb_save = QComboBox()
        self.cmb_save.setEditable(True)
        self.cmb_save.lineEdit().setPlaceholderText(t(r"例：%APPDATA%\Nightreign\<SteamID>\NR0000.sl2"))
        b_save_browse = QPushButton(t("瀏覽…"), objectName="ghost")
        b_save_detect = QPushButton(t("偵測"), objectName="ghost")
        self.b_audit = QPushButton(t("🔍 檢查存檔"), objectName="primary")
        b_save_browse.clicked.connect(self._browse_save)
        b_save_detect.clicked.connect(lambda: self._detect_saves())
        self.b_audit.clicked.connect(self._audit)
        for x in (self.cmb_save, b_save_browse, b_save_detect, self.b_audit):
            ah.addWidget(x, 1 if x is self.cmb_save else 0)
        av.addLayout(ah)
        oh = QHBoxLayout()
        self.cb_audit_bad = QCheckBox(t("只列出有問題的遺物"))
        self.cb_audit_bad.setChecked(True)
        self.cb_audit_bad.toggled.connect(lambda _on: self._render_audit_view())
        oh.addWidget(self.cb_audit_bad)
        oh.addWidget(QLabel(t("只讀取存檔，不會修改。依本工具內建的遊戲資料判斷，結果僅供參考。"), objectName="hint", wordWrap=True), 1)
        av.addLayout(oh)
        self.audit_view = QTextBrowser()
        self.audit_view.setHtml(f"<p style='color:{DIM}'>{t('選擇存檔後按「檢查存檔」，列出存檔中不合法的遺物。')}</p>")
        av.addWidget(self.audit_view, 1)
        tabs.addTab(a, t("存檔檢查"))
        self._detect_saves(quiet=True)

        # --- backup tab
        b = QWidget()
        bv = QVBoxLayout(b)
        self.backup_info = QLabel(wordWrap=True, textFormat=Qt.RichText)
        self.backup_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bv.addWidget(self.backup_info)
        bh = QHBoxLayout()
        self.b_backup = QPushButton(t("🗂 立即備份"))
        b_open = QPushButton(t("開啟備份資料夾"), objectName="ghost")
        self.cb_auto = QCheckBox(t("寫入前自動備份（每次開啟工具後的第一次寫入）"))
        self.b_backup.clicked.connect(self._backup)
        b_open.clicked.connect(lambda: self.msg(t("備份資料夾：") + self.svc.open_backup_dir()))
        self.cb_auto.toggled.connect(lambda on: self.svc.save_settings({"autoBackup": on}))
        for x in (self.b_backup, b_open, self.cb_auto):
            bh.addWidget(x)
        bh.addStretch()
        bv.addLayout(bh)
        self.backup_list = QListWidget()
        bv.addWidget(self.backup_list, 1)
        tabs.addTab(b, t("備份"))
        self.tabs = tabs
        self._update_base_badge()
        return tabs

    # ------------------------------------------------------------- helpers
    @property
    def lang(self) -> str:
        return i18n.get_language()

    def name_of(self, e: dict) -> str:
        return i18n.name_of(e)

    def _update_base_badge(self):
        loaded = self.svc._base is not None
        self.base_badge.setObjectName("badgeOk" if loaded else "badgeWarn")
        self.base_badge.setText(t("已載入") if loaded else t("未載入"))
        _repolish(self.base_badge)

    def msg(self, text: str, kind: str = "ok"):
        color = {"ok": OK, "err": BAD, "warn": WARN, "info": "#e6e2d8"}[kind]
        bg = {"ok": "#132010", "err": "#261212", "warn": "#221c0e", "info": "#18181c"}[kind]
        lines = [html.escape(ln) for ln in text.split("\n")]
        lines = ["&nbsp;" * (len(ln) - len(ln.lstrip(" "))) + ln.lstrip(" ") for ln in lines]   # keep indentation
        self.log.append(
            f"<div style='background:{bg};border-left:3px solid {color};padding:4px 8px;margin:3px 0;color:{color}'>"
            f"{'<br>'.join(lines)}</div>"
        )
        self.statusBar().showMessage(text.split("\n")[0], 8000)

    def request(self) -> dict:
        eff = [x for x in self.slots if x is not None]
        cur = []
        if self.mode == "deep":
            cur = [self.curses[i] for i in range(3) if self.curse_allowed(i) and self.curses[i] is not None]
        return {"effects": eff, "curses": cur, "mode": self.mode, "dlc": self.dlc,
                "groups": [g for g, on in self.groups.items() if on]}

    def run(self, button: QPushButton | None, fn, on_ok, *args):
        if self.busy:
            return
        self.busy = True
        self.statusBar().showMessage(t("處理中…"))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        orig_text = ""
        if button:
            orig_text = button.text()
            button.setText(t("處理中…"))
            button.setEnabled(False)
        task = Task(fn, args, on_ok, button, orig_text=orig_text)
        task.sig.done.connect(self._task_done)
        self._tasks.add(task)
        self.pool.start(task)

    @Slot(object)
    def _task_done(self, payload):
        task, ok, result = payload
        self._tasks.discard(task)
        self.busy = False
        QApplication.restoreOverrideCursor()
        if task.button and task.orig_text:
            task.button.setText(task.orig_text)
        self.update_buttons()
        if task.button and task.button not in (self.b_sim, self.b_live, self.b_export, self.b_restore, self.b_status):
            task.button.setEnabled(True)
        if ok:
            task.on_ok(result)
        else:
            self.msg("✗ " + result, "err")

    # ------------------------------------------------------------- presets
    def _mode_presets(self) -> list[dict]:
        return [p for p in self.presets if p.get("mode") == self.mode]

    def _refresh_presets(self):
        self.cmb_preset.blockSignals(True)
        self.cmb_preset.clear()
        items = self._mode_presets()
        self.cmb_preset.addItem(t("選擇常用配裝…") if items else t("尚無常用配裝"), None)
        for p in items:
            self.cmb_preset.addItem(p["name"], p)
        self.cmb_preset.setCurrentIndex(0)
        self.cmb_preset.blockSignals(False)
        self.b_del_preset.setEnabled(False)

    def _apply_preset(self, idx: int):
        p = self.cmb_preset.itemData(idx)
        self.b_del_preset.setEnabled(p is not None)
        if not p:
            return
        self.slots = [x if x in self.idx else None for x in p.get("slots", [None, None, None])][:3]
        self.slots += [None] * (3 - len(self.slots))
        self.curses = [x if x in self.idx else None for x in p.get("curses", [None, None, None])][:3]
        self.curses += [None] * (3 - len(self.curses))
        self.changed()

    def _save_preset(self, name: str | None = None):
        if not any(x is not None for x in self.slots) and not any(x is not None for x in self.curses):
            self.msg(t("請先選擇至少 1 個詞條再儲存配裝"), "warn")
            return
        if name is None:
            text, ok = QInputDialog.getText(self, t("儲存常用配裝"), t("配裝名稱："))
            if not ok:
                return
            name = text.strip()
        name = name.strip()[:60]
        if not name:
            return
        entry = {"name": name, "mode": self.mode, "slots": list(self.slots), "curses": list(self.curses)}
        self.presets = [p for p in self.presets if not (p.get("mode") == self.mode and p.get("name") == name)]
        self.presets.insert(0, entry)
        self.svc.save_settings({"presets": self.presets})
        self.presets = list(self.svc.settings.get("presets", []))
        self._refresh_presets()
        idx = self.cmb_preset.findText(name)
        if idx > 0:
            self.cmb_preset.setCurrentIndex(idx)
            self.b_del_preset.setEnabled(True)
        self.msg(t("已儲存配裝：{name}", name=name))

    def _delete_preset(self):
        p = self.cmb_preset.currentData()
        if not p:
            return
        self.presets = [x for x in self.presets if not (x.get("mode") == p["mode"] and x.get("name") == p["name"])]
        self.svc.save_settings({"presets": self.presets})
        self._refresh_presets()
        self.msg(t("已刪除配裝：{name}", name=p["name"]), "info")

    # ------------------------------------------------------------- relic library
    def _toggle_library(self, on: bool):
        self.library.setVisible(on)
        if on:
            sizes = self.body_split.sizes()
            if sizes[0] < 300:
                self.body_split.setSizes([430, max(sizes[1] - 430, 700)])
        self.svc.save_settings({"sidebarOpen": on})

    def load_relic_into_picker(self, relic_id: int, effects, curses):
        """Put a relic's effects into the selector (normal / deep mode from the relic)."""
        rel = self.svc.relic_idx.get(relic_id)
        if rel is None:
            return
        if rel["group"] == "unique":
            self.msg(t("唯一遺物的詞條是固定的，無法抽選"), "warn")
            return
        self.set_mode("deep" if rel["isDeep"] else "normal")
        effs = [e for e in effects if e not in (-1, None) and e in self.idx]
        self.slots = (effs + [None] * 3)[:3]
        if self.mode == "deep":
            self.curses = [c if c not in (-1, None) and c in self.idx else None for c in list(curses)[:3]]
            self.curses += [None] * (3 - len(self.curses))
        else:
            self.curses = [None] * 3
        self.changed()
        self.msg(t("已把「{name}」的詞條放進抽選器", name=self.name_of(rel)), "info")

    # ------------------------------------------------------------- selection state
    def curse_allowed(self, i: int) -> bool:
        """Deep relics: a curse belongs to an A-pool slot; an empty slot may carry one too (random A effect)."""
        eid = self.slots[i]
        return self.mode == "deep" and (eid is None or self.idx[eid]["needsCurse"])

    def pool_effects(self) -> list[dict]:
        if self.mode == "normal":
            return [e for e in self.idx.values() if not e["isCurse"] and "normal" in e["pools"]]
        return [e for e in self.idx.values() if not e["isCurse"] and {"deepA", "deepB", "deepC"} & set(e["pools"])]

    def conflict_reason(self, e: dict, skip: tuple[str, int]) -> str:
        others = [(eid, t("詞條 {n}", n=i + 1)) for i, eid in enumerate(self.slots) if eid is not None and skip != ("slot", i)]
        if self.mode == "deep":
            others += [(cid, t("負面詞條 {n}", n=i + 1)) for i, cid in enumerate(self.curses)
                       if cid is not None and self.curse_allowed(i) and skip != ("curse", i)]
        for oid, where in others:
            if oid == e["id"]:
                return t("已在{where}", where=where)
            if e["compatibilityId"] != -1 and self.idx[oid]["compatibilityId"] == e["compatibilityId"]:
                return t("與{where}互斥", where=where)
        return ""

    def tags(self, e: dict) -> list[tuple[str, str]]:
        tg: list[tuple[str, str]] = []
        if self.mode == "deep":
            tg.append((t("A池·需詛咒"), "a") if e["needsCurse"] else (t("B/C池"), "bc"))
        elif "normal_102" not in e["pools"]:
            tg.append(("1.03", "new"))
        if 0 < len(e["heroes"]) < 10:
            tg.append(("/".join(hero_name(h) for h in e["heroes"]), "hero"))
        return tg

    def open_picker(self, i: int, curse: bool):
        if curse:
            rows = [(e, self.conflict_reason(e, ("curse", i)), []) for e in self.idx.values() if e["isCurse"]]
            title = t("選擇詞條 {n} 的負面詞條", n=i + 1)
        else:
            effs = self.pool_effects()
            rows = [(e, self.conflict_reason(e, ("slot", i)), self.tags(e)) for e in sorted(effs, key=lambda e: e["id"])]
            title = t("選擇{title}", title=f"e{i + 1}" if self.mode == "normal" else t("詞條 {n}", n=i + 1))
        dlg = EffectPicker(self, title, rows, self.name_of, show_pool_filter=(not curse and self.mode == "deep"),
                           hero=None if curse else self.hero)
        accepted = dlg.exec()
        if not curse:
            self.hero = dlg.hero                # the Nightfarer filter carries over to the next picker
        if accepted and dlg.chosen is not None:
            (self.set_curse if curse else self.set_slot)(i, dlg.chosen)

    def set_slot(self, i, eid):
        self.slots[i] = eid
        if eid is not None and not self.idx[eid]["needsCurse"]:
            self.curses[i] = None
        self.changed()

    def set_curse(self, i, cid):
        self.curses[i] = cid
        self.changed()

    def swap(self, a, b):
        if 0 <= b < 3:
            self.slots[a], self.slots[b] = self.slots[b], self.slots[a]
            self.curses[a], self.curses[b] = self.curses[b], self.curses[a]
            self.changed()

    def set_mode(self, mode):
        self.btn_normal.setChecked(mode == "normal")
        self.btn_deep.setChecked(mode == "deep")
        if mode != self.mode:
            self.mode = mode
            self.slots, self.curses = [None] * 3, [None] * 3
            self._last_sim = None
            self.sim_stale.setVisible(False)
            self.sim.setHtml(f"<p style='color:{DIM}'>{t('按「模擬結果」查看每種遺物會抽出什麼。')}</p>")
            self._refresh_presets()
            self.changed()

    def clear_all(self):
        self.slots, self.curses = [None] * 3, [None] * 3
        self.changed()

    def random_combo(self):
        pool = self.pool_effects()
        if self.mode == "normal" and not self.dlc:
            pool = [e for e in pool if "normal_102" in e["pools"]]
        elif self.mode == "deep" and not self.dlc:
            pool = [e for e in pool if "deepA" in e["pools"] or "deepB" in e["pools"]]
        groups: dict = {}
        for e in pool:
            groups.setdefault(e["compatibilityId"] if e["compatibilityId"] != -1 else f"id{e['id']}", []).append(e)
        k = min(3, len(groups))
        if k == 0:
            return
        picks = [random.choice(g)["id"] for g in random.sample(list(groups.values()), k)]
        self.slots = picks + [None] * (3 - k)
        self.curses = [None] * 3
        if self.mode == "deep":
            used_compat = {self.idx[p]["compatibilityId"] for p in picks if self.idx[p]["compatibilityId"] != -1}
            used_ids = set(picks)
            curses = [e for e in self.idx.values() if e["isCurse"]]
            random.shuffle(curses)
            for i, p in enumerate(picks):
                if self.idx[p]["needsCurse"]:
                    c = next((c for c in curses if c["id"] not in used_ids
                              and (c["compatibilityId"] == -1 or c["compatibilityId"] not in used_compat)), None)
                    if c:
                        self.curses[i] = c["id"]
                        used_ids.add(c["id"])
                        if c["compatibilityId"] != -1:
                            used_compat.add(c["compatibilityId"])
        self.changed()

    def _dlc_changed(self, on):
        self.dlc = on
        self.changed()

    def _lang_changed(self):
        """Switch the UI language: remember it (settings.json), then rebuild every widget in the new language."""
        code = self.cmb_lang.currentData()
        if code == self.lang or self.busy:
            return
        self.svc.save_settings({"language": code})
        self.svc.lang = i18n.set_language(code)
        saved = (self.ed_reg.text(), self.ed_out.text(), self.log.toHtml(), self.tabs.currentIndex(), self.cb_auto.isChecked(),
                 self.cmb_save.currentText(), self.cb_audit_bad.isChecked())
        self.data = self.svc.init()
        self._build()
        self.ed_reg.setText(saved[0])
        self.ed_out.setText(saved[1])
        self.log.setHtml(saved[2])
        self.tabs.setCurrentIndex(saved[3])
        self.cb_auto.blockSignals(True)
        self.cb_auto.setChecked(saved[4])
        self.cb_auto.blockSignals(False)
        self.cmb_save.setEditText(saved[5])
        self.cb_audit_bad.setChecked(saved[6])
        if self.audit_res is not None:        # audit texts are language dependent: re-read
            try:
                self.audit_res = self.svc.audit_save(self.audit_res["path"])
                self._render_audit_view()
            except ServiceError:
                self.audit_res = None
            self.library.set_audit(self.audit_res)
        self._last_sim = None                       # simulation labels were produced in the old language
        self.sim_stale.setVisible(False)
        self.render_backup(self.svc.backup_status())
        if self.check_res is not None:
            self.check_res = self.svc.check(self.request())       # check texts are language dependent too
        self.refresh_all()

    def _group_toggled(self, g, on):
        self.groups[g] = on
        self.changed()

    def changed(self):
        req = self.request()
        self.check_res = self.svc.check(req) if req["effects"] else None
        if self._last_sim is not None:
            self.sim_stale.setVisible(True)
        self.refresh_all()

    # ------------------------------------------------------------- rendering
    def refresh_all(self):
        for s in self.slot_widgets:
            s.refresh()
        self.slot_hint.setText(
            t("一般遺物：e1 放最想要的詞條。寫入後 細膩＝e1、端正＝e1＋e2、遼闊＝e1＋e2＋e3（100%）。"
              "只選 1～2 條時，其餘槽位隨機但不會與所選詞條衝突。") if self.mode == "normal" else
            t("深夜遺物：模板（AAA／AB…）由遊戲決定，只能做到高機率。A 池詞條必定附帶負面詞條；B／C 池詞條不帶。"
              "空槽可以只指定負面詞條（配在隨機 A 池詞條上）。"))
        c = self.check_res
        if not c:
            self.verdict.setObjectName("badgeDim")
            self.verdict.setText(t("未選擇"))
            _repolish(self.verdict)
            self.checks.setText("")
            self.order.setText(f"<span style='color:{DIM}'>{t('選擇詞條後可預覽遊戲內的排列順序')}</span>")
        else:
            self.verdict.setObjectName("badgeOk" if c["ok"] else "badgeBad")
            self.verdict.setText(f"✓ {t('合法')}" if c["ok"] else f"✗ {t('不合法')}")
            _repolish(self.verdict)
            rows = "".join(
                f"<tr><td style='color:{OK if x['ok'] else BAD};padding-right:6px'>{'✓' if x['ok'] else '✗'}</td>"
                f"<td style='color:{GOLD};padding-right:10px;white-space:nowrap'>{html.escape(x['rule'])}</td>"
                f"<td>{html.escape(x['msg'])}</td></tr>" for x in c["checks"])
            self.checks.setText(f"<table cellspacing=3>{rows}</table>")

            items = [
                f"<div style='margin:2px 0'><span style='color:{GOLD}'>◆</span> "
                f"<span>{html.escape(self.name_of(self.idx[i]))}</span> "
                f"<span style='color:{DIM};font-size:9pt'>#{i} · sortId {self.idx[i]['sortId']}</span></div>"
                for i in c["order"]
            ]
            if self.mode == "deep":
                curses = [self.curses[k] for k in range(3) if self.curse_allowed(k) and self.curses[k] is not None]
                for cid in curses:
                    items.append(
                        f"<div style='margin:2px 0;color:#e89a91'><span>▾ {t('詛咒：')}</span>"
                        f"{html.escape(self.name_of(self.idx[cid]))} "
                        f"<span style='color:{DIM};font-size:9pt'>#{cid}</span></div>"
                    )
            self.order.setText("".join(items))

        allowed = self.data["normalGroups"] if self.mode == "normal" else self.data["deepGroups"]
        for g, (cb, st, row) in self.group_rows.items():
            row.setVisible(g in allowed)
            s = c["groups"].get(g) if c else None
            st.setText("" if not s else (f"<span style='color:{OK}'>✓ {t('可套用')}</span>" if s["ok"]
                                         else f"<span style='color:{BAD}'>✗ {html.escape(s['msg'])}</span>"))
        self.update_buttons()

    def update_buttons(self):
        ok = bool(self.check_res and self.check_res["ok"]) and not self.busy
        live = self.data["liveSupported"]
        has_base = self.svc._base is not None
        need_base_tip = "" if has_base else t("需先載入原版 regulation.bin")
        self.b_sim.setEnabled(ok)
        self.b_export.setEnabled(ok)
        self.b_live.setEnabled(ok and live)
        self.b_sim.setToolTip(need_base_tip)
        self.b_export.setToolTip(need_base_tip)
        self.b_live.setToolTip(need_base_tip if live else t("即時寫入只能在 Windows 上使用（目前平台：{platform}）。", platform=self.data["platform"]))
        self.cmb_lang.setEnabled(not self.busy)      # the UI is rebuilt on a language change: not while a task runs
        self.b_restore.setEnabled(live and not self.busy)
        self.b_status.setEnabled(live and not self.busy)
        self.live_hint.setText(
            t("即時寫入：遊戲需以關閉 EAC 的方式啟動（例如 me3）並進入圓桌廳堂；重開遊戲即恢復原狀。權限不足時請以系統管理員身分執行。")
            if live else t("即時寫入只能在 Windows 上使用（目前平台：{platform}）。", platform=self.data["platform"]))

    def render_backup(self, b: dict):
        lines = []
        lines.append(f"<div style='color:{OK}'>✓ {t('遊戲 regulation.bin：')}<code>{html.escape(b['gameRegulation'])}</code></div>"
                     if b["gameRegulation"] else f"<div style='color:{BAD}'>✗ {t('找不到遊戲的 regulation.bin（請在「寫入」頁填入路徑）')}</div>")
        if b["saveDirs"]:
            for s in b["saveDirs"]:
                acc = t("；").join(f"{a['steamId']}（{t('、').join(f for f in a['files'] if f.endswith(('.sl2', '.co2')))}）"
                                   for a in s["accounts"])
                lines.append(f"<div style='color:{OK}'>✓ {t('遊戲存檔：')}<code>{html.escape(s['dir'])}</code>　{t('帳號')} {html.escape(acc)}</div>")
        else:
            lines.append(f"<div style='color:{BAD}'>✗ {t('找不到遊戲存檔（%APPDATA%\\Nightreign）')}</div>")
        lines.append(f"<div>{t('備份位置：')}<code>{html.escape(b['backupDir'])}</code></div>")
        if b.get("sessionBackup"):
            lines.append(f"<div style='color:{OK}'>{t('本次已備份：')}{html.escape(b['sessionBackup']['name'])}</div>")
        self.backup_info.setText("".join(lines))
        self.cb_auto.blockSignals(True)
        self.cb_auto.setChecked(b.get("autoBackup", True) is not False)
        self.cb_auto.blockSignals(False)
        self.backup_list.clear()
        for x in b["backups"]:
            self.backup_list.addItem(t("{name}　{reason}・{n} 個檔案・{mb:.1f} MB", name=x["name"],
                                       reason=t("手動") if x["reason"] == "manual" else t("寫入前自動"),
                                       n=x["files"], mb=x["bytes"] / 1e6)
                                     + (t("・{n} 個失敗", n=len(x["errors"])) if x["errors"] else ""))
        if not b["backups"]:
            self.backup_list.addItem(t("尚無備份"))

    @staticmethod
    def _bar_html(pct: float, color: str) -> str:
        w = max(0, min(100, int(round(pct * 100))))
        if w <= 0:
            return "<table width=90 cellspacing=0 cellpadding=0 style='background:#232329'><tr><td height=5></td></tr></table>"
        if w >= 100:
            return f"<table width=90 cellspacing=0 cellpadding=0 style='background:{color}'><tr><td height=5></td></tr></table>"
        return (f"<table width=90 cellspacing=0 cellpadding=0 style='background:#232329'>"
                f"<tr><td width={w}% height=5 style='background:{color}'></td><td width={100 - w}%></td></tr></table>")

    def render_sim(self, res: dict):
        self.sim_stale.setVisible(False)

        def label(ids):
            return t("　＋　").join(html.escape(self.name_of(self.idx[i])) if i in self.idx else str(i) for i in ids)

        out = []
        for f in res["sim"]:
            note = f" <span style='color:{DIM}'>（{html.escape(f['note'])}）</span>" if f["note"] else ""
            out.append(f"<h3 style='color:{GOLD2};margin:10px 0 4px'>{html.escape(f['label'])}{note}</h3>"
                       "<table width='100%' cellspacing=0 cellpadding=4>")
            for s in f["shapes"]:
                cell = []
                if s["empty"] > 0:
                    cell.append(f"<div style='color:{BAD}'>{t('空槽（非法遺物）')} {s['empty'] * 100:.0f}%</div>")
                if s["best"] > 0:
                    cell.append(
                        f"<table cellspacing=0 cellpadding=0><tr>"
                        f"<td style='color:{OK};font-weight:600;padding-right:8px'>{t('含 {n} 條所選詞條：{pct:.0f}%', n=s['best'], pct=s['hit'] * 100)}</td>"
                        f"<td valign=middle>{self._bar_html(s['hit'], OK)}</td></tr></table>"
                    )
                for o in s["outcomes"]:
                    cur = f"<span style='color:#e89a91'>　｜{t('詛咒：')}{label(o['curses'])}</span>" if o["curses"] else ""
                    pct_txt = f"{o['pct'] * 100:.{1 if o['pct'] < .1 else 0}f}%"
                    cell.append(
                        f"<table width='100%' cellspacing=0 cellpadding=1><tr>"
                        f"<td>{label(o['effects'])}{cur}</td>"
                        f"<td width=96 align=right valign=middle>{self._bar_html(o['pct'], GOLD)}</td>"
                        f"<td width=48 align=right style='color:{DIM}'>{pct_txt}</td>"
                        f"</tr></table>"
                    )
                if s["more"]:
                    cell.append(f"<div style='color:{DIM}'>{t('…另有 {n} 種結果', n=s['more'])}</div>")
                out.append(f"<tr><td style='color:{GOLD};white-space:nowrap;border-top:1px solid #26262c' width=120 valign=top>"
                           f"{html.escape(s['shape'])}</td><td style='border-top:1px solid #26262c'>{''.join(cell)}</td></tr>")
            out.append("</table>")
        self.sim.setHtml("".join(out))

    # ------------------------------------------------------------- actions
    def _browse_reg(self):
        p, _ = QFileDialog.getOpenFileName(self, t("選擇原版 regulation.bin"), self.ed_reg.text(), t("regulation.bin (*.bin);;所有檔案 (*)"))
        if p:
            self.ed_reg.setText(p)
            self._load_reg()

    # ------------------------------------------------------------- save audit
    def _detect_saves(self, quiet: bool = False):
        cur = self.cmb_save.currentText()
        files = self.svc.save_files()
        self.cmb_save.clear()
        self.cmb_save.addItems(files)
        if cur:
            self.cmb_save.setEditText(cur)
        elif not files and not quiet:
            self.msg(t("找不到遊戲存檔（%APPDATA%\\Nightreign）"), "warn")

    def _browse_save(self):
        p, _ = QFileDialog.getOpenFileName(self, t("選擇存檔"), self.cmb_save.currentText(),
                                           t("Nightreign 存檔 (*.sl2 *.co2);;所有檔案 (*)"))
        if p:
            self.cmb_save.setEditText(p)
            self._audit()

    def _audit(self):
        self.run(self.b_audit, self.svc.audit_save, self.render_audit, self.cmb_save.currentText())

    def render_audit(self, res: dict | None):
        self.audit_res = res
        self._render_audit_view()
        self.library.set_audit(res)
        if res is not None:
            kind = "err" if res["bad"] else "warn" if res["warn"] else "ok"
            self.msg(t("存檔檢查：{total} 件遺物，不合法 {bad} 件、需注意 {warn} 件", **{k: res[k] for k in ("total", "bad", "warn")}), kind)

    def _render_audit_view(self):
        res = self.audit_res
        if res is None:
            return
        only_bad = self.cb_audit_bad.isChecked()
        esc = html.escape
        colors = {0: "#d0574a", 1: "#5a8fd8", 2: "#d8b84a", 3: "#5fb36a"}
        out = [f"<p>{t('存檔：')}<code>{esc(res['path'])}</code></p>"]
        if not res["slots"]:
            out.append(f"<p style='color:{WARN}'>{t('存檔中沒有角色欄位')}</p>")
        for s in res["slots"]:
            head = t("欄位 {n}：{name}", n=s["index"] + 1, name=s["name"])
            cnt = t("{total} 件遺物，不合法 {bad} 件、需注意 {warn} 件", total=s["total"], bad=s["bad"], warn=s["warn"])
            col = BAD if s["bad"] else WARN if s["warn"] else OK
            out.append(f"<h3 style='color:{GOLD2};margin:10px 0 2px'>{esc(head)}　<span style='color:{col};font-size:10pt'>{esc(cnt)}</span></h3>")
            notes = []
            if not s["checksumOk"]:
                notes.append(t("此欄位的 MD5 校驗不符（存檔可能損壞或被修改過）"))
            if s["note"]:
                notes.append(t("找不到背包清單，已列出所有遺物紀錄（可能包含已賣掉的遺物）"))
            for n in notes:
                out.append(f"<div style='color:{WARN}'>⚠ {esc(n)}</div>")
            rows = [r for r in s["relics"] if r["status"] != "ok" or not only_bad]
            if not rows:
                out.append(f"<div style='color:{OK}'>✓ {t('沒有發現不合法的遺物')}</div>" if not s["bad"] and not s["warn"]
                           else f"<div style='color:{DIM}'>{t('（沒有符合條件的遺物）')}</div>")
                continue
            out.append("<table width='100%' cellspacing=0 cellpadding=4>")
            for r in rows:
                mark = {"ok": (OK, "✓"), "warn": (WARN, "⚠"), "bad": (BAD, "✗")}[r["status"]]
                dot = f"<span style='color:{colors.get(r['color'], DIM)}'>●</span> "
                tags = (f" <span style='color:{BLUE}'>{t('深夜')}</span>" if r["deep"] else "") + (" ★" if r["favorite"] else "")
                effs = []
                for i, e in enumerate(r["effects"]):
                    effs.append(f"<div>{esc(e['name'])} <span style='color:{DIM}'>{e['id']}</span></div>")
                    c = r["curses"][i] if i < len(r["curses"]) else None
                    if c:
                        effs.append(f"<div style='color:#e89a91'>　└ {esc(c['name'])} <span style='color:{DIM}'>{c['id']}</span></div>")
                for c in r["curses"][len(r["effects"]):]:
                    if c:
                        effs.append(f"<div style='color:#e89a91'>　└ {esc(c['name'])} <span style='color:{DIM}'>{c['id']}</span></div>")
                iss = "".join(f"<div style='color:{BAD if i['level'] == 'error' else WARN}'>{'✗' if i['level'] == 'error' else '⚠'} {esc(i['msg'])}</div>"
                              for i in r["issues"])
                out.append(f"<tr><td valign=top style='color:{mark[0]}'>{mark[1]}</td>"
                           f"<td valign=top width='28%'>{dot}{esc(r['name'])} <span style='color:{DIM}'>{r['id']}</span>{tags}</td>"
                           f"<td valign=top width='36%'>{''.join(effs) or '—'}</td><td valign=top>{iss}</td></tr>")
            out.append("</table>")
            if s["leftovers"]:
                out.append(f"<div style='color:{DIM}'>{t('另有 {n} 筆已不在背包中的遺物紀錄（賣掉或分解後殘留），已略過', n=s['leftovers'])}</div>")
        self.audit_view.setHtml("".join(out))

    def _browse_out(self):
        p, _ = QFileDialog.getSaveFileName(self, t("另存 regulation.bin"), self.ed_out.text() or "regulation.bin", "regulation.bin (*.bin)")
        if p:
            self.ed_out.setText(p)

    def _detect(self):
        r = self.svc.detect()
        if r["regulation"]:
            self.ed_reg.setText(r["regulation"][0])
            self._load_reg()
        self.msg(r["message"], "ok" if r["regulation"] else "warn")

    def _load_reg(self):
        def work(path):
            self.svc.save_settings({"regulation": path})
            self.svc.baseline()
            return self.svc.base_info
        self.run(self.b_load, work, lambda info: (self.base_info.setText(info), self.msg(info),
                                                  self._update_base_badge(),
                                                  self.render_backup(self.svc.backup_status()), self.changed()),
                 self.ed_reg.text())

    def _simulate(self):
        def ok(r):
            self._last_sim = r
            for w in r["warnings"]:
                self.msg("⚠ " + w, "warn")
            self.msg(t("模擬完成：套用 {n} 個來源、修改 {rows} 列（尚未寫入）", n=len(r["families"]), rows=r["rows"]))
            self.render_sim(r)
            self.tabs.setCurrentWidget(self.sim_tab)
        self.run(self.b_sim, self.svc.simulate, ok, self.request())

    def _export(self):
        req = {**self.request(), "out": self.ed_out.text()}
        self.run(self.b_export, self.svc.export, self._after_write, req)

    def _live(self, action):
        btn = {"force": self.b_live, "restore": self.b_restore, "status": self.b_status}[action]
        if action == "force" and QMessageBox.question(
                self, t("寫入遊戲記憶體"), t("確定要把目前的選擇寫入執行中的遊戲嗎？\n（遊戲需以關閉 EAC 的方式啟動；重開遊戲即恢復原狀）")) != QMessageBox.Yes:
            return
        self.run(btn, self.svc.live, self._after_write if action == "force"
                 else (lambda r: self.msg(r["message"], "err" if r.get("eacActive") else "ok")),
                 action, self.request())

    def _after_write(self, r):
        for w in r.get("warnings", []):
            self.msg("⚠ " + w, "warn")
        self.msg("✓ " + r["message"])
        self.render_backup(self.svc.backup_status())

    def _backup(self):
        def ok(r):
            self.msg("✓ " + t("已備份 {n} 個檔案（{mb:.1f} MB）到 {dir}", n=r["files"], mb=r["bytes"] / 1e6, dir=r["dir"])
                     + (t("；部分檔案失敗: ") + t("；").join(r["errors"]) if r["errors"] else ""))
            self.render_backup(self.svc.backup_status())
        self.run(self.b_backup, self.svc.backup, ok, "manual")


# ---------------------------------------------------------------------------- disclaimer
def show_disclaimer(parent, svc: RelicService, require: bool) -> bool:
    """require=True: first start; the user must accept to continue (returns False if declined)."""
    d = svc.disclaimer()
    dlg = QDialog(parent)
    dlg.setWindowTitle(d["title"])
    dlg.resize(620, 440)
    lay = QVBoxLayout(dlg)
    lay.setSpacing(10)
    hdr = QLabel(f"<span style='color:{GOLD2};font-size:13pt;font-weight:600'>⚠ {html.escape(d['title'])}</span>")
    lay.addWidget(hdr)
    body = QTextBrowser()
    body.setPlainText(d["text"])
    lay.addWidget(body, 1)
    btns = QHBoxLayout()
    btns.addStretch()
    accepted = [False]
    if require:
        b_no = QPushButton(t("不同意並離開"), objectName="ghost")
        b_ok = QPushButton(t("我已了解並同意，風險自負"), objectName="primary")
        b_no.clicked.connect(dlg.reject)
        b_ok.clicked.connect(lambda: (accepted.__setitem__(0, True), dlg.accept()))
        btns.addWidget(b_no)
        btns.addWidget(b_ok)
    else:
        b_close = QPushButton(t("關閉"), objectName="primary")
        b_close.clicked.connect(dlg.accept)
        btns.addWidget(b_close)
    lay.addLayout(btns)
    dlg.exec()
    if not require:
        return True
    if accepted[0]:
        svc.accept_disclaimer()
        return True
    return False


# ---------------------------------------------------------------------------- entry
def _install_excepthook():
    log_dir = LOG_DIR

    def hook(t, v, tb):
        text = "".join(traceback.format_exception(t, v, tb))
        try:
            log_dir.mkdir(exist_ok=True)
            with (log_dir / "error.log").open("a", encoding="utf-8") as f:
                f.write(f"[{datetime.now().isoformat(timespec='seconds')}]\n{text}\n")
        except OSError:
            pass
        if QApplication.instance():
            QMessageBox.critical(None, t("發生錯誤"), t("{err}\n\n詳細內容已寫入 {path}", err=v, path=log_dir / "error.log"))
        sys.__excepthook__(t, v, tb)
    sys.excepthook = hook


def main() -> int:
    _install_excepthook()
    app = QApplication(sys.argv)
    app.setStyle(NightreignStyle())
    families = ["Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC"]
    font = QFont()
    font.setFamilies(families)
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(QSS)
    win = MainWindow()
    screen = app.primaryScreen()
    if screen:                                   # never open taller/wider than the usable screen area
        avail = screen.availableGeometry()
        win.resize(min(win.width(), int(avail.width() * 0.95)), min(win.height(), int(avail.height() * 0.92)))
    if not win.svc.disclaimer()["accepted"] and not show_disclaimer(None, win.svc, require=True):
        return 0
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
