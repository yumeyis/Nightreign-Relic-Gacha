# 開發文件

> 本文件從 README 移出，供開發者參考。貢獻流程與規範見 [CONTRIBUTING.md](../CONTRIBUTING.md)。

## 建置與測試

```sh
git clone https://github.com/yumeyis/Nightreign-Relic-Gacha.git && cd Nightreign-Relic-Gacha
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # Windows：.venv\Scripts\pip ...

python tools/relic_qt.py                       # 桌面版
python tools/relic_ui.py                       # 網頁版
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -t .     # 測試（不需要遊戲檔案）
python tools/build_windows.py                  # 打包免安裝資料夾版 → dist/（Linux／macOS／Windows 皆可執行）
pyinstaller --noconfirm --clean tools/relic_gacha.spec   # 單一執行檔 → dist/（要產生 .exe 需在 Windows 上執行）
python tools/relic_qt.py --smoke-test report.json           # 非互動式自我測試（CI 也會用它測試建置好的 exe）
python tools/build_data.py && python tools/build_list_md.py           # 重建 data/ 與 docs/relic-list.md
```

- 測試使用以內附參數資料建立的模擬 `regulation.bin`，不需要遊戲檔案。
- `docs/` 引用了 `Reference/Smithbox` 下的原始碼位置。如果想對照，請把 [Smithbox](https://github.com/vawser/Smithbox) clone 到該資料夾（此資料夾已列入 `.gitignore`）。

## 專案結構

```
nrrelic/            核心程式庫
  paths.py            資源／設定／備份路徑（原始碼、免安裝版、單一執行檔）
  regulation.py       regulation.bin：AES-256-CBC、DCX（ZSTD／DFLT）、BND4，直接修改原檔內容
  param.py            PARAM 讀取與 AttachEffectTableParam 逐列存取
  tables.py           遺物相關表的目錄（商店、出擊獎勵、深夜模板）
  rules.py            即時合法性檢查
  planner.py          權重寫入計畫與抽取模擬
  eac.py              Easy Anti-Cheat 服務與程序偵測
  live.py             即時修改遊戲記憶體（Windows，移植自 Smithbox Param Reloader）
  backup.py           Steam／存檔位置偵測與備份
  savefile.py         唯讀解析存檔（NR0000.sl2）中的遺物、遊戲內組合與目前裝備
  audit.py            存檔中遺物的逐件合法性檢查（docs/save-audit.md）
  combos.py           遺物組合（容器＋3 一般槽＋3 深夜槽）：檢查、與存檔比對、匯入匯出（combos.json）
  disclaimer.py       免責聲明文字與版本（繁中／英文）
  i18n.py             介面語言偵測與 t()；i18n_en.py = 英文翻譯
  service.py          兩種介面共用的邏輯
  qt_app.py           PySide6 桌面版介面
  qt_library.py       桌面版左側可收合的遺物庫與遺物組合
  ui_server.py        網頁版介面的本機伺服器
  selftest.py         非互動式自我測試（--smoke-test）
ui/                 網頁版介面（HTML／CSS／JS）
tools/              進入點：relic_qt.py、relic_ui.py、regtool.py、build_*.py
data/               整理後的遺物／詞條／抽取表資料（原始資料在 data/raw）
docs/               規則文件與截圖
tests/              單元測試（模擬 regulation、模擬記憶體、模擬 Steam 與存檔資料夾）
```

## 運作原理

遺物詞條是從 `AttachEffectTableParam` 的加權表中抽出來的：
- 每個槽位抽一條，並跳過「ID 或**互斥組**已經出現在這件遺物上」的詞條。
- 最後依 `(effectSortId, ID)` 排序顯示。

| 遺物種類 | 表 | 工具寫入的內容 |
|---|---|---|
| 商店情景原石（1.03 現行池） | `110 / 210 / 310` | j0＝{e1}、j1＝{e2}、j2＝{e3}，結果固定 |
| 商店情景原石（1.02 舊池） | `100 / 200 / 300` | 同上 |
| 出擊獎勵第 0–9 組 | `100k000 / 100k001 / 100k002` | 同上，10 組全部 |
| 深夜遺物 | A `2000000`、B `2100000`、C `2200000`、詛咒 `3000000` | 選中的詞條＝100，另補「3 − 已選數」條不衝突的填充詞條＝1 |

- `chanceWeight`（無 DLC）和 `chanceWeight_dlc`（擁有 DLC）分開計算、都會寫入；每個欄位只給原版在同一個 DLC 狀態下抽得到的詞條權重。
- 沒有選詞條的表保留原版權重，只排除會和所選詞條衝突的列。
- 寫入前會證明兩種 DLC 狀態下每個模板都不會空槽、不會抽到原版抽不到的詞條；基準檔看起來已被修改，或 `regulation.bin` 的遺物詞條比內建資料新時，會拒絕寫入。

詳見 [relic-tables.md](relic-tables.md)。

## 命令列工具 regtool

```sh
regtool info     regulation.bin                       # 檔案結構、DCX 壓縮類型、各表狀態
regtool selftest regulation.bin                       # 解密 → 解壓 → 重壓 → 加密，確認可完整往返
regtool dump     regulation.bin --table 110           # 列出一張表
regtool export   regulation.bin --out tables.csv      # 匯出所有遺物表（可用 Excel 編輯）
regtool import   regulation.bin --csv tables.csv --out mod/regulation.bin
regtool force    regulation.bin --effects 7010500,7340000,7000002 --scope normal --out mod/regulation.bin
regtool force    regulation.bin --effects 6001400,6630000 --curses 6820000 --scope deep --dry-run

# 僅限 Windows：即時修改執行中的遊戲（偵測到 EAC 時一律拒絕）
regtool eac                                           # 診斷 EAC 是否正在執行
regtool live-info    regulation.bin
regtool live-dump    regulation.bin --table 110       # 比較記憶體與基準檔的權重
regtool live-force   regulation.bin --effects 7010500,7340000,7000002 --scope normal
regtool live-restore regulation.bin
```

- 範圍（`--scope`）：`shop102`、`shop103`、`reward0`…`reward9`、`deep102`、`deep103`，或別名 `shop`、`reward`、`normal`、`deep`。
- 免安裝版請用 `regtool.bat`；從原始碼執行請用 `python tools/regtool.py`。
