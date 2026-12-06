<div align="center">

# Nightreign Relic Gacha

**黑夜君臨（ELDEN RING NIGHTREIGN）遺物詞條抽選・合法性檢查・`AttachEffectTableParam` 編輯工具**

選好想要的遺物詞條、確認組合合法，再讓遊戲抽出那件遺物。
寫入方式有兩種：直接寫入執行中的遊戲記憶體（和 Smithbox 按 F5 重載 param 相同），或產生修改後的 `regulation.bin`。

[English](README.md) | **繁體中文**

[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![Platform: Windows](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white)
![UI: PySide6](https://img.shields.io/badge/UI-PySide6%20%2F%20Qt%206-41CD52?logo=qt&logoColor=white)
![Game: v1.03 + DLC](https://img.shields.io/badge/game%20data-v1.03%20%2B%20DLC-c9a45c)

<img src="docs/images/zh-TW/screenshot-normal.png" alt="遺物詞條抽選：一般遺物與模擬結果" width="860">

</div>

> [!WARNING]
> **非官方的玩家工具，請審慎使用，風險自負；只在離線狀態使用。**
> - 可能造成**存檔損毀**，或導致**帳號受限、被封鎖**；作者不負任何責任。使用前請閱讀完整的 **[免責聲明](DISCLAIMER.md#繁體中文)**。
> - 修改遊戲記憶體或 `regulation.bin` 時，遊戲必須以**關閉 Easy Anti-Cheat（EAC）** 的方式啟動，例如使用 [me3](https://github.com/garyttierney/me3)。
> - 帶著修改過的檔案或非法遺物上線，有被封鎖的風險。
> - 請務必保留備份（本工具會自動幫你備份）。

---

## 目錄

- [功能](#功能)
- [下載與快速開始](#下載與快速開始)
- [使用方式](#使用方式)
- [遺物規則文件](#遺物規則文件)
- [開發](#開發)
- [常見問題](#常見問題)
- [參與貢獻](#參與貢獻) · [致謝](#致謝) · [免責聲明](#免責聲明) · [授權](#授權)

## 功能

- **詞條選擇器**：支援一般遺物和深夜遺物。
  - 可用繁中、英文、簡中或 ID 搜尋，也可同時依角色與分類（能力值、攻擊力、出擊時的武器…）篩選。
  - 會互斥或重複的詞條會變灰，並標示原因。
- **繁體中文／English 介面**：第一次啟動時依系統語言自動選擇（無法判別時用英文），可在右上角的語言選單切換；
  選擇會記錄在 `settings.json`。詞條名稱跟隨介面語言。
- **存檔檢查**（唯讀）：讀取 `NR0000.sl2`，依角色欄位列出所有不合法的遺物（遺物 ID 非法、詞條不在池內、重複／互斥、順序錯誤、負面詞條配對、唯一遺物被修改或重複持有）。
- **遺物庫與遺物組合**：選擇器左側可收合的側欄。
  - 列出存檔中的遺物，有自己的篩選器（一般／深夜、顏色、詞條分類、角色、最愛、有問題、已用／未用於組合）。
  - 可模擬容器的 3 個一般槽＋3 個深夜槽搭配，檢查槽位顏色、一般／深夜槽、不可疊加的詞條與其他角色的專屬詞條；每件遺物都會顯示被哪些組合使用。
  - 組合存在 `combos.json`，可匯出／匯入 JSON 分享，不會修改存檔。
  - 「存檔組合」分頁列出每個角色**目前裝備的遺物**和**遊戲內儲存的組合**（唯讀），可把單件遺物或整組複製到自訂組合，或匯出分享。
- **即時合法性檢查**：
  - 檢查詞條是否可抽、ID 是否重複、互斥組、負面詞條規則、各遺物來源能否抽到、DLC。
  - 預覽遊戲中的排列順序。
  - 載入 `regulation.bin` 後，改用**你的遊戲版本的實際權重**判斷。
- **一般遺物結果固定**：細膩＝e1、端正＝e1＋e2、遼闊＝e1＋e2＋e3，**100%**。適用於商店情景原石和全部 10 組出擊獎勵。
- **深夜遺物**：模板相符時命中率約 94–98%，可搭配負面詞條，而且不會出現空槽（非法遺物）。
- **抽取模擬**：依遊戲的抽取演算法，列出每種尺寸或深夜模板會抽出什麼。
- **即時寫入遊戲記憶體**：
  - 這是 Smithbox *Param Reloader* 的 Python 移植。
  - 不覆蓋任何檔案，重開遊戲即恢復原狀。
  - 寫入前會逐列比對記憶體和你的 `regulation.bin`，不一致就不寫入。
- **匯出修改後的 `regulation.bin`**：給 me3 等 mod 載入器使用。
- **自動備份**：
  - 第一次寫入前，自動備份遊戲的 `regulation.bin` 和存檔資料夾（`%APPDATA%\Nightreign`）。
  - 自動偵測 Steam 安裝位置與存檔位置。
- **兩種 Windows 發行版**：單一 `.exe`，或免安裝資料夾版。兩者都不必安裝 Python 或 Visual C++ 執行環境，也都附網頁版介面。
- **三語資料與完整文件**：所有遺物和詞條都有英文、繁中、簡中名稱，規則文件都附上來源。

<details>
<summary><b>更多截圖</b></summary>
<br>

| 詞條選擇視窗 | 深夜遺物與負面詞條 |
|---|---|
| <img src="docs/images/zh-TW/screenshot-picker.png" alt="詞條選擇視窗" width="420"> | <img src="docs/images/zh-TW/screenshot-deep.png" alt="深夜遺物模擬" width="420"> |

| 遺物庫：存檔中的遊戲內組合 | 存檔檢查 |
|---|---|
| <img src="docs/images/zh-TW/screenshot-library.png" alt="遺物庫側欄的存檔組合分頁" width="420"> | <img src="docs/images/zh-TW/screenshot-save-check.png" alt="存檔檢查分頁" width="420"> |

</details>

## 下載與快速開始

1. 從 [**最新版本（Releases）**](../../releases/latest) 下載**其中一種**：

   | 檔案 | 說明 |
   |---|---|
   | `NightreignRelicGacha-*-win64.exe` | **單一執行檔**：放在一個獨立資料夾後雙擊即可。設定、`logs\`、`Backup\` 會建立在它旁邊。每次啟動都要先自我解壓，所以開啟稍慢。 |
   | `NightreignRelicGacha-*-win64.zip` | **免安裝資料夾版**：解壓縮到可寫入的位置（不要放在 `Program Files`），再雙擊 `Start-RelicGacha.bat`。啟動較快，並附命令列工具。 |

   - 可以用 `SHA256SUMS.txt` 驗證下載的檔案。
   - 檔案沒有程式碼簽章，Windows SmartScreen 可能顯示「Windows 已保護您的電腦」；請按「其他資訊 → 仍要執行」。
2. 啟動程式。
3. 在「寫入」分頁中，工具會自動偵測遊戲的 `Game\regulation.bin`，按 **載入**。
4. 選擇詞條 → 確認 **✓ 合法** → **模擬結果** → **寫入遊戲記憶體（即時）** 或 **匯出**。
5. 去商店買情景原石或完成出擊，就會拿到選好的遺物。即時寫入的修改在重開遊戲後就會消失。

| 單一執行檔 | 免安裝資料夾版 | 用途 |
|---|---|---|
| `…-win64.exe` | `Start-RelicGacha.bat` | 桌面版（PySide6），主要介面 |
| `…-win64.exe --web` | `Start-WebUI.bat` | 網頁版，在瀏覽器開啟 `http://127.0.0.1:8765/` |
| — | `Start-RelicGacha-Console.bat` | 桌面版，另外顯示主控台視窗，用於排除問題 |
| — | `regtool.bat` | 命令列工具 |

啟動時的錯誤會寫入 `logs\error.log`：單一執行檔版在 exe 旁邊，免安裝資料夾版在 `app\logs\`。

> [!NOTE]
> 即時寫入時，遊戲必須以**關閉 EAC** 的方式啟動並進入圓桌廳堂。工具會先檢查 EAC 的服務與程序，**偵測到 EAC 正在執行時一律拒絕操作、不碰觸遊戲**；診斷結果可在「遊戲&EAC狀態偵測」或 `regtool eac` 查看。
> 若出現「OpenProcess 失敗」，請以系統管理員身分執行啟動檔。

## 使用方式

1. **選擇詞條**：
   - 一般遺物：**e1** 放最想要的詞條，每種尺寸都會有它。
   - 深夜遺物：A 池詞條一定附帶 1 條負面詞條，可以指定，也可以留空讓遊戲隨機抽。
2. **檢查合法性**：右側會列出每條規則（R1–R6）的結果、遊戲中的排列順序，以及哪些遺物來源抽得到這個組合。
3. **勾選套用範圍**：商店（1.03／1.02 池）、出擊獎勵、深夜遺物（1.02 A＋B／1.03 A＋C）。
4. **模擬**：查看每種尺寸或深夜模板的結果。
5. **寫入**：
   - **即時**：修改執行中遊戲的記憶體。重開遊戲或按「還原」即可恢復。
   - **匯出**：另存修改後的 `regulation.bin`，用 me3 等 mod 載入器載入，不要直接覆蓋遊戲檔案。
6. **備份**：
   - 每次開啟工具後的第一次寫入前，會把 `Game\regulation.bin` 和 `%APPDATA%\Nightreign` 複製到啟動檔旁的 `Backup\<日期時間>\`，並附上 SHA-256 清單。
   - 也可隨時按「立即備份」。
7. **存檔檢查**：在「存檔檢查」分頁選擇 `NR0000.sl2`（會自動偵測），按「檢查存檔」。只讀取存檔，不合法的遺物會依角色欄位列出原因。
8. **遺物庫與遺物組合**：按左上角「☰ 遺物庫」，再按「讀取存檔」（讀「存檔檢查」分頁的存檔），或按「開啟…」自行選擇存檔檔案。
   - 點選遺物可查看它被哪些組合使用，或按「加入組合…」、「開啟抽選器」（把它的詞條放進抽選器）。
   - 在「自訂組合」分頁選擇角色和容器，點選槽位從存檔中挑遺物；「更多」可重新命名、複製、刪除、匯入、匯出。
   - 匯入別人分享的組合時，會標出你持有哪些遺物（詞條完全相同才算）。
   - 「存檔組合」分頁是遊戲內的組合與各角色目前的裝備：按槽位的「＋」把那件遺物複製到自訂組合，「更多」可複製整組或匯出。

## 遺物規則文件

| 文件 | 主題 |
|---|---|
| [relic-rules.md](docs/relic-rules.md) | **總覽**：生成流程與合法規則 R1–R7 |
| [normal-relics.md](docs/normal-relics.md) | 一般遺物：商店與出擊獎勵、ID 編碼、各槽權重、10 組獎勵、機率 |
| [deep-relics.md](docs/deep-relics.md) | 深夜遺物：A／B／C 池、模板、1.02 與 1.03、DLC |
| [deep-relic-curses.md](docs/deep-relic-curses.md) | 負面詞條（詛咒）：配對規則、24 條清單、機率 |
| [unique-relics.md](docs/unique-relics.md) | 唯一／固定詞條遺物與非法 ID 範圍 |
| [effect-mechanics.md](docs/effect-mechanics.md) | 互斥組、排序、不可疊加組、角色限定、容器顏色槽 |
| [relic-tables.md](docs/relic-tables.md) | 抽取表目錄、強制詞條的作法、regtool 與即時寫入 |
| [save-audit.md](docs/save-audit.md) | 從存檔讀取遺物、存檔檢查，以及詞條以外的非法條件 |
| [relic-list.md](docs/relic-list.md) | 所有遺物與詞條的英文、繁中、簡中名稱（自動產生） |

## 開發

運作原理、命令列工具 regtool、開發環境、建置指令、測試與專案結構請見 [docs/development.md](docs/development.md)（繁體中文）。

## 常見問題

<details>
<summary><b>會被封鎖嗎？</b></summary>

黑夜君臨使用 Kernel 級 Easy Anti-Cheat。
- 請只在離線、關閉 EAC 的狀態下使用。
- 上線前請還原原版檔案或重開遊戲。
- 不要製作非法遺物。

使用風險由你自行承擔。
</details>

<details>
<summary><b>遊戲更新後怎麼辦？</b></summary>

- 載入新的原版 `regulation.bin` 即可；合法性檢查與寫入都會使用它的實際權重。
- 若即時寫入顯示「找不到 param 特徵碼（AOB）」或「列數與基準檔不符」：請等待工具更新，或用 `--offsets` 指定新版 Smithbox 的 *Param Reloader* 偏移檔。
</details>

<details>
<summary><b>為什麼深夜遺物不是 100%？</b></summary>

- 深夜模板（AAA、AB…）由掉落表決定，而且所有 A 槽共用同一張表，所以工具只能讓你選的詞條在每次抽取中佔絕對優勢。
- 有兩條以上 A 池詞條時，哪條負面詞條配給哪條詞條也無法控制。

詳見 [deep-relic-curses.md](docs/deep-relic-curses.md)。
</details>

<details>
<summary><b>怎麼還原存檔？</b></summary>

1. 關閉遊戲。
2. 把 `Backup\<日期時間>\regulation.bin` 複製回遊戲的 `Game\` 資料夾。
3. 把 `Backup\<日期時間>\save\` 的內容複製回 `%APPDATA%\Nightreign`。
</details>

## 參與貢獻

歡迎回報問題、修正規則或提交 Pull Request，請先閱讀 [CONTRIBUTING.md](CONTRIBUTING.md) 與 [行為準則](CODE_OF_CONDUCT.md)。安全性問題請見 [SECURITY.md](SECURITY.md)。

## 致謝

- [Smithbox](https://github.com/vawser/Smithbox)（GPL-3.0）：param 定義與欄位說明、SoulsFormats，以及本工具移植的 Param Reloader。
- [BlueWhiteCloud/nightreign-relic-build-tool](https://github.com/BlueWhiteCloud/nightreign-relic-build-tool)、[alfizari/Elden-Ring-Nightreign-Save-Editor](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor)（MIT）：param 與文字資料。
- [sganggs/nightreign-relic-checker](https://github.com/sganggs/nightreign-relic-checker)、[dremary/Night-vassal](https://github.com/dremary/Night-vassal)、[goblock2021/RelicPicker](https://github.com/goblock2021/RelicPicker)、[my-missy.com](https://my-missy.com/nightreign-relics) 與各社群 wiki：研究參考。
- [Aaryam-S/Nightreign-Relic-Manager](https://github.com/Aaryam-S/Nightreign-Relic-Manager)、[cetusk/ERN_RelicForge](https://github.com/cetusk/ERN_RelicForge)、[HogChampTV/nightreign-relic-optimizer](https://github.com/HogChampTV/nightreign-relic-optimizer)：存檔格式參考（只採用事實）。

## 免責聲明

本工具**依現狀提供，不附帶任何擔保**。使用本工具可能違反遊戲服務條款，並可能導致**存檔損毀、道具或進度遺失，或帳號受限、被封鎖**。使用風險完全由你自行承擔，作者與貢獻者對任何損害或損失概不負責。桌面版與網頁版第一次啟動時都會要求你同意免責聲明。完整內容（英文／繁體中文）見 **[DISCLAIMER.md](DISCLAIMER.md)**。

## 授權

Copyright (C) 2026 yumeyis

本專案部分程式碼移植自 Smithbox（GPL-3.0），因此以 **[GNU General Public License v3.0](LICENSE)**（GPL-3.0-only）授權。第三方程式碼、資料與內附軟體的授權見 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

ELDEN RING NIGHTREIGN 及所有相關名稱、文字與資料的權利屬於 FromSoftware, Inc.／Bandai Namco Entertainment Inc.。本專案為非官方的玩家作品，與上述公司無關，也未獲其認可。
