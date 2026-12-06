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


@unittest.skipIf(qa is None, "PySide6 not installed")
class QtLibraryTests(unittest.TestCase):
    def test_relic_library_and_combinations(self):
        import nrrelic.qt_library as ql
        from tests.save_fixture import build_save, slot_plain
        app = QApplication.instance() or QApplication([])
        self.addCleanup(qa.i18n.set_language, "zh_tw")
        a = (1000002, [7010500, 7080000, 6630000], ())
        b = (1000000, [7120000], ())
        deep = (2010000, [6003000], ())
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            save = d / "NR0000.sl2"
            save.write_bytes(build_save({0: slot_plain([a, b, deep], name="Tarnished")}))
            before = save.read_bytes()
            (d / "settings.json").write_text('{"autoBackup": false, "language": "zh_tw"}')
            with mock.patch.object(svc, "SETTINGS", d / "settings.json"), \
                    mock.patch.object(svc, "COMBOS", d / "combos.json"), \
                    mock.patch.object(svc, "BACKUP_DIR", d / "Backup"), \
                    mock.patch("nrrelic.backup.detect_regulation", return_value=[]), \
                    mock.patch("nrrelic.backup.detect_save_dirs", return_value=[d]):
                w = qa.MainWindow()
                lib = w.library
                self.assertFalse(lib.isVisibleTo(w))                 # collapsed by default, remembered when opened
                w.b_library.setChecked(True)
                self.assertTrue(lib.isVisibleTo(w))
                self.assertTrue(json.loads((d / "settings.json").read_text())["sidebarOpen"])
                self.assertIn("尚未讀取存檔", lib.cmb_char.currentText())

                w._audit()
                end = time.time() + 30
                while w.busy and time.time() < end:
                    app.processEvents()
                    time.sleep(0.02)
                self.assertEqual(lib.list.count(), 3)
                # filters: kind, color, category, text
                lib.cmb_kind.setCurrentIndex(lib.cmb_kind.findData("deep"))
                self.assertEqual(lib.list.count(), 1)
                lib.reset_filters()
                lib.color_btns[0].setChecked(False)
                self.assertEqual(lib.list.count(), 0)
                lib.reset_filters()
                lib.search.setText("耐力")
                self.assertLess(lib.list.count(), 3)
                lib.reset_filters()
                lib.cmb_hero.setCurrentIndex(lib.cmb_hero.findData("Guardian"))    # 7010500 is Wylder only
                self.assertEqual(lib.list.count(), 2)
                lib.reset_filters()

                # add the first relic to a new combination, then the deep one to the same combination
                rows = lib.rows()
                self.assertTrue(lib.add_relic_to_combo(rows[0], None, name="My build"))
                c = lib.current()
                self.assertEqual(c["name"], "My build")
                self.assertEqual(c["normal"][0]["relic"], a[0])
                self.assertTrue(lib.add_relic_to_combo(rows[2], c["id"]))
                self.assertEqual(lib.current()["deep"][0]["relic"], deep[0])
                self.assertEqual(lib.slot_rows["normal"][0].status.text(), "持有")
                lib.cmb_status.setCurrentIndex(lib.cmb_status.findData("unused"))
                self.assertEqual(lib.list.count(), 1)
                lib.reset_filters()
                lib.list.setCurrentRow(0)
                self.assertIn("My build", lib.detail.text())

                # vessel with no free red normal slot -> asks which slot to replace
                lib.cmb_vessel.setCurrentIndex(lib.cmb_vessel.findData(1000))       # normal [red, red, blue]
                self.assertEqual(lib.current()["vessel"], 1000)
                self.assertTrue(lib.add_relic_to_combo(rows[1], c["id"]))           # -> normal slot 2
                with mock.patch.object(ql.QInputDialog, "getItem", return_value=("一般槽 1", True)):
                    self.assertTrue(lib.add_relic_to_combo(rows[1], c["id"]))
                self.assertEqual([s and s["relic"] for s in lib.current()["normal"]], [b[0], b[0], None])
                self.assertIn("不可疊加", lib.summary.text())                       # same exclusivity twice

                # choose a relic for a slot (dialog mocked), clear it, send to the selector
                def pick_first(dlg):
                    dlg.chosen = dlg.rows[0]
                    return True
                with mock.patch.object(ql.RelicChooser, "exec", pick_first):
                    lib.choose_for_slot("normal", 0)
                self.assertEqual(lib.current()["normal"][0]["relic"], a[0])
                lib.set_combo_slot("normal", 1, None)
                self.assertIsNone(lib.current()["normal"][1])
                lib.send_slot_to_picker("normal", 0)
                self.assertEqual((w.mode, w.slots), ("normal", a[1]))
                lib.send_slot_to_picker("deep", 0)
                self.assertEqual((w.mode, w.slots), ("deep", [6003000, None, None]))

                # rename, duplicate, export, import, delete
                lib.rename("Renamed")
                lib.duplicate()
                self.assertEqual([x["name"] for x in w.svc.combos()], ["Renamed", "Renamed 的複本"])
                out = d / "share.json"
                lib.export_file(False, str(out))
                self.assertEqual(len(json.loads(out.read_text(encoding="utf-8"))["combos"]), 1)
                lib.import_file(str(out))
                self.assertEqual(len(w.svc.combos()), 3)
                lib.delete(confirm=False)
                self.assertEqual(len(w.svc.combos()), 2)

                # language switch rebuilds the panel and keeps the save / combination
                cid = lib.current()["id"]
                w.cmb_lang.setCurrentIndex(w.cmb_lang.findData("en"))
                self.assertIsNot(w.library, lib)
                self.assertEqual(w.library.current()["id"], cid)
                self.assertEqual(w.library.list.count(), 3)
                self.assertIn("Tarnished", w.library.cmb_char.currentText())
                self.assertEqual(save.read_bytes(), before)                      # the save is never written
                w.close()

    def test_ingame_presets_are_read_only(self):
        from tests.save_fixture import build_save, handle_of, loadout_block, slot_plain
        app = QApplication.instance() or QApplication([])
        a = (1000002, [7010500, 7080000, 6630000], ())
        deep = (2010000, [6003000], ())
        block = loadout_block(equipped={1: (1000, [handle_of(0), 0, 0, handle_of(1), 0, 0])},
                              presets=[(1, "Boss", 1000, [handle_of(0), 0, 0, handle_of(1), 0, 0])])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            save = d / "NR0000.sl2"
            save.write_bytes(build_save({0: slot_plain([a, deep], name="Tarnished", loadouts=block)}))
            before = save.read_bytes()
            (d / "settings.json").write_text('{"autoBackup": false, "language": "zh_tw"}')
            with mock.patch.object(svc, "SETTINGS", d / "settings.json"), \
                    mock.patch.object(svc, "COMBOS", d / "combos.json"), \
                    mock.patch.object(svc, "BACKUP_DIR", d / "Backup"), \
                    mock.patch("nrrelic.backup.detect_regulation", return_value=[]), \
                    mock.patch("nrrelic.backup.detect_save_dirs", return_value=[d]):
                w = qa.MainWindow()
                lib = w.library
                w._audit()
                end = time.time() + 30
                while w.busy and time.time() < end:
                    app.processEvents()
                    time.sleep(0.02)
                self.assertIsNone(lib.current())                    # in-game combinations have their own tab
                self.assertEqual([lib.cmb_saved.itemText(i) for i in range(lib.cmb_saved.count())],
                                 ["目前裝備：追蹤者", "Boss（裝備中）"])
                lib.select_saved("save:0:p:0")
                self.assertEqual(lib.saved_rows["normal"][0].status.text(), "持有")
                self.assertEqual(lib.saved_rows["normal"][0].b_clear.text(), "＋")
                lib.cmb_status.setCurrentIndex(lib.cmb_status.findData("ingame"))
                self.assertEqual(lib.list.count(), 2)
                lib.reset_filters()
                lib.list.setCurrentRow(0)
                self.assertIn("［遊戲］Boss", lib.detail.text())
                lib._detail_link("combo:save:0:eq:1")
                self.assertEqual((lib.tabs.currentIndex(), lib.saved_current()["source"]), (2, "equipped"))
                lib.select_saved("save:0:p:0")
                lib.list.setCurrentRow(1)
                lib.show_saved_slot("normal", 0)                    # click a slot: shown in the relic list
                self.assertEqual((lib.tabs.currentIndex(), lib.selected()["id"]), (0, a[0]))

                # copy single relics: into a new combination (same Nightfarer / vessel), then into that one
                lib.tabs.setCurrentIndex(2)
                self.assertTrue(lib.copy_saved_slot("normal", 0, cid=None, name="Mine"))
                mine = w.svc.combos()[0]
                self.assertEqual((mine["name"], mine["hero"], mine["vessel"]), ("Mine", "Wylder", 1000))
                self.assertEqual(lib.tabs.currentIndex(), 2)        # stays on the in-game tab
                self.assertTrue(lib.copy_saved_slot("deep", 0, cid=mine["id"]))
                mine = w.svc.combos()[0]
                self.assertEqual((mine["normal"][0]["relic"], mine["deep"][0]["relic"]), (a[0], deep[0]))
                self.assertFalse(lib.copy_saved_slot("normal", 1, cid=mine["id"]))     # empty slot

                out = d / "share.json"
                lib.export_file(False, str(out), c=lib.saved_current())
                self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["combos"][0]["name"], "Boss")
                lib.duplicate(lib.saved_current())                  # whole combination
                self.assertEqual(lib.tabs.currentIndex(), 1)
                self.assertEqual([x["name"] for x in w.svc.combos()], ["Mine", "Boss"])
                self.assertEqual(lib.current()["name"], "Boss")
                with mock.patch.object(qa.QFileDialog, "getOpenFileName", return_value=(str(save), "")):
                    lib.b_open.click()                              # choose a save file from the library
                end = time.time() + 30
                while w.busy and time.time() < end:
                    app.processEvents()
                    time.sleep(0.02)
                self.assertEqual(w.cmb_save.currentText(), str(save))
                self.assertEqual(lib.cmb_saved.count(), 2)
                self.assertEqual(save.read_bytes(), before)
                w.close()
