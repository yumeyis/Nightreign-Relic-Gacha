# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Smoke test of the PySide6 window (offscreen). Skipped when PySide6 is not installed."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import nrrelic.qt_app as qa
except ImportError:  # pragma: no cover
    qa = None

import nrrelic.service as svc
from tests.fixture import build_regulation


@unittest.skipIf(qa is None, "PySide6 not installed")
class QtAppTests(unittest.TestCase):
    def test_window_check_simulate_export(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            reg = d / "regulation.bin"
            reg.write_bytes(build_regulation())
            (d / "settings.json").write_text(f'{{"regulation": "{reg.as_posix()}", "out": "", "autoBackup": false, "language": "zh_tw"}}')
            with mock.patch.object(svc, "SETTINGS", d / "settings.json"), \
                    mock.patch.object(svc, "BACKUP_DIR", d / "Backup"), \
                    mock.patch("nrrelic.backup.detect_regulation", return_value=[]), \
                    mock.patch.object(qa.QMessageBox, "question", return_value=qa.QMessageBox.Yes):
                w = qa.MainWindow()
                w.set_slot(0, 7010500)
                w.set_slot(1, 7340000)
                self.assertTrue(w.check_res["ok"])
                self.assertTrue(w.b_sim.isEnabled())
                # conflicting pick is greyed out with a reason
                duchess = w.idx[7010700]                      # same compat group (900) as 7010500
                self.assertIn("互斥", w.conflict_reason(duchess, ("slot", 2)))
                w._simulate()
                end = time.time() + 30
                while w.busy and time.time() < end:
                    app.processEvents()
                    time.sleep(0.02)
                self.assertIn("含 2 條所選詞條：100%", w.sim.toPlainText())
                w.ed_out.setText(str(d / "out" / "regulation.bin"))
                w._export()
                end = time.time() + 30
                while w.busy and time.time() < end:
                    app.processEvents()
                    time.sleep(0.02)
                self.assertTrue((d / "out" / "regulation.bin").is_file())
                # language switch rebuilds the UI in the new language and remembers the choice
                idx_en = w.cmb_lang.findData("en")
                w.cmb_lang.setCurrentIndex(idx_en)
                self.assertEqual(w.lang, "en")
                self.assertEqual(w.btn_deep.text(), "Deep relics")
                self.assertIn(w.idx[7010500]["name_en"], w.slot_widgets[0].pick.text())
                self.assertIn("Legal", w.verdict.text())
                self.assertEqual(w.ed_out.text(), str(d / "out" / "regulation.bin"))      # entered values survive
                self.assertEqual(w.cmb_lang.currentData(), "en")
                self.assertEqual(json.loads((d / "settings.json").read_text())["language"], "en")
                w.render_sim(w.svc.simulate(w.request()))
                self.assertIn(w.idx[7010500]["name_en"], w.sim.toPlainText())
                self.assertIn("Contains 2 chosen effect(s): 100%", w.sim.toPlainText())
                w.cmb_lang.setCurrentIndex(w.cmb_lang.findData("zh_tw"))
                self.assertEqual(w.btn_deep.text(), "深夜遺物")
                # deep random_combo without DLC only picks legal combinations
                w.set_mode("deep")
                w.cb_dlc.setChecked(False)
                for _ in range(15):
                    w.random_combo()
                    self.assertTrue(w.check_res and w.check_res["ok"], w.check_res)
                # a curse may sit on an empty deep slot (it lands on a random A-pool effect)
                w.clear_all()
                self.assertFalse(w.slot_widgets[1].curse_box.isVisibleTo(w))     # nothing chosen yet
                w.set_slot(0, 6630000)                                           # B/C pool: no curse
                self.assertFalse(w.slot_widgets[0].curse_box.isVisibleTo(w))
                self.assertTrue(w.slot_widgets[1].curse_box.isVisibleTo(w))
                w.set_curse(1, 6820000)
                self.assertEqual(w.request()["curses"], [6820000])
                self.assertTrue(w.check_res["ok"], w.check_res)
                self.assertNotIn("deepMode", w.request())
                w.close()

    def test_save_audit_tab(self):
        from tests.save_fixture import build_save, slot_plain
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            save = d / "NR0000.sl2"
            save.write_bytes(build_save({0: slot_plain([(1000002, [7010500, 7080000, 6630000], ()),
                                                        (1000002, [6630000, 7080000, 7010500], ())], name="Tarnished")}))
            (d / "settings.json").write_text('{"autoBackup": false, "language": "zh_tw"}')
            with mock.patch.object(svc, "SETTINGS", d / "settings.json"), \
                    mock.patch.object(svc, "BACKUP_DIR", d / "Backup"), \
                    mock.patch("nrrelic.backup.detect_regulation", return_value=[]), \
                    mock.patch("nrrelic.backup.detect_save_dirs", return_value=[d]):
                w = qa.MainWindow()
                self.assertEqual(w.cmb_save.currentText(), str(save))        # detected on start
                w._audit()
                end = time.time() + 30
                while w.busy and time.time() < end:
                    app.processEvents()
                    time.sleep(0.02)
                text = w.audit_view.toPlainText()
                self.assertIn("Tarnished", text)
                self.assertIn("不合法 1 件", text)
                self.assertIn("順序錯誤", text)
                self.assertEqual(text.count("遼闊的火燃情景"), 1)              # the legal one is filtered out
                w.cb_audit_bad.setChecked(False)
                self.assertEqual(w.audit_view.toPlainText().count("遼闊的火燃情景"), 2)
                w.cmb_lang.setCurrentIndex(w.cmb_lang.findData("en"))        # results are re-read in English
                self.assertIn("Grand Burning Scene", w.audit_view.toPlainText())
                self.assertFalse(w.cb_audit_bad.isChecked())
                self.assertEqual(w.cmb_save.currentText(), str(save))
                w.close()

    def test_presets_picker_and_stale_sim(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            reg = d / "regulation.bin"
            reg.write_bytes(build_regulation())
            (d / "settings.json").write_text(f'{{"regulation": "{reg.as_posix()}", "out": "", "autoBackup": false, "language": "zh_tw"}}')
            with mock.patch.object(svc, "SETTINGS", d / "settings.json"), \
                    mock.patch.object(svc, "BACKUP_DIR", d / "Backup"), \
                    mock.patch("nrrelic.backup.detect_regulation", return_value=[]):
                w = qa.MainWindow()
                # preset save, clear, apply, delete
                w.set_slot(0, 7010500)
                w.set_slot(1, 7340000)
                w._save_preset("Test Build")
                w.clear_all()
                self.assertEqual(w.slots, [None, None, None])
                pidx = w.cmb_preset.findText("Test Build")
                self.assertGreater(pidx, 0)
                w._apply_preset(pidx)
                self.assertEqual(w.slots[:2], [7010500, 7340000])
                w.cmb_preset.setCurrentIndex(pidx)
                w._delete_preset()
                self.assertEqual(w.cmb_preset.findText("Test Build"), -1)

                # stale simulation banner
                w._simulate()
                end = time.time() + 30
                while w.busy and time.time() < end:
                    app.processEvents()
                    time.sleep(0.02)
                self.assertFalse(w.sim_stale.isVisibleTo(w))
                w.set_slot(2, 7000002)
                self.assertTrue(w.sim_stale.isVisibleTo(w))

                # EffectPicker multi-keyword search, pool filter, category sidebar & reset
                w.set_mode("deep")
                rows = [(e, "", w.tags(e)) for e in sorted(w.pool_effects(), key=lambda x: x["id"])]
                dlg = qa.EffectPicker(w, "test", rows, w.name_of, show_pool_filter=True, hero="")
                dlg.show()
                app.processEvents()
                dlg.search.setText("短劍 恢復")
                self.assertGreater(dlg.list.count(), 0)
                self.assertIsNotNone(dlg.list.item(0).data(qa.ROLE_ID))
                self.assertTrue(dlg.b_reset.isVisibleTo(dlg))
                dlg.search.setText("zzz_nonexistent_effect_xyz")
                self.assertEqual(dlg.list.count(), 1)
                self.assertIsNone(dlg.list.item(0).data(qa.ROLE_ID))
                dlg.search.setText("")
                dlg._set_pool_filter("a")
                self.assertGreater(dlg.list.count(), 0)
                for row_i in range(min(10, dlg.list.count())):
                    eid = dlg.list.item(row_i).data(qa.ROLE_ID)
                    self.assertTrue(w.idx[eid]["needsCurse"])

                # Category sidebar selection
                dlg._set_pool_filter("all")
                total_all = dlg.list.count()
                dlg.set_category("attack")
                self.assertEqual(dlg.cat, "attack")
                self.assertGreater(dlg.list.count(), 0)
                self.assertLess(dlg.list.count(), total_all)
                self.assertEqual(dlg.cat_list.currentItem().data(qa.CAT_ROLE_KEY), "attack")
                for row_i in range(min(10, dlg.list.count())):
                    eid = dlg.list.item(row_i).data(qa.ROLE_ID)
                    self.assertIn("attack", w.idx[eid]["categories"])

                # Collapsible weapon-types group
                self.assertFalse(dlg._weapons_expanded)
                self.assertTrue(dlg._weapon_items)
                self.assertTrue(all(it.isHidden() for it in dlg._weapon_items))
                dlg._toggle_weapons()
                self.assertTrue(dlg._weapons_expanded)
                self.assertFalse(any(it.isHidden() for it in dlg._weapon_items))
                dlg._toggle_weapons()
                self.assertFalse(dlg._weapons_expanded)
                dlg.set_category("weapon:dagger")
                self.assertTrue(dlg._weapons_expanded)
                self.assertGreater(dlg.list.count(), 0)
                for row_i in range(dlg.list.count()):
                    eid = dlg.list.item(row_i).data(qa.ROLE_ID)
                    self.assertIn("weapon:dagger", w.idx[eid]["categories"])

                # Nightfarer filter + reset
                dlg.set_category("")
                dlg.cmb_hero.setCurrentIndex(dlg.cmb_hero.findData("Wylder"))
                self.assertEqual(dlg.hero, "Wylder")
                self.assertGreater(dlg.list.count(), 0)
                for row_i in range(dlg.list.count()):
                    eid = dlg.list.item(row_i).data(qa.ROLE_ID)
                    self.assertIn("Wylder", w.idx[eid]["heroes"])
                dlg.search.setText("物理")
                dlg._set_pool_filter("bc")
                dlg._reset_filters()
                self.assertEqual(dlg.search.text(), "")
                self.assertEqual(dlg.hero, "")
                self.assertEqual(dlg.cat, "")
                self.assertEqual(dlg.pool_filter, "all")
                self.assertFalse(dlg.b_reset.isVisibleTo(dlg))
                self.assertEqual(dlg.list.count(), total_all)
                app.processEvents()
                dlg.close()
                w.close()


if __name__ == "__main__":
    unittest.main()
