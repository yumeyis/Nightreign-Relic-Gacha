# 遺物抽取表（AttachEffectTableParam）與 regtool 使用說明

> 整理日期：2026-12-04。表的結構來自 param 資料（`data/raw/Param`，Regulation 1.03.4 ≡ 1.03.5 + DLC）並與 Smithbox 欄位說明互相核對。各表「在遊戲哪裡被用到」則參考了社群工具（RelicPicker、Night-vassal、nightreign-relic-mcp）與 Smithbox 的版本差異檔；**沒有原版 ItemLotParam 數值**，標「推論」者未經實機驗證。

## 1. 表的格式

`AttachEffectTableParam` 每列 12 bytes，**同一個 row ID 的多列組成一張表**：

| 偏移 | 型別 | 欄位 | 說明 |
|---|---|---|---|
| +0 | u8 | disableParam_NT | 遊戲不使用 |
| +4 | s32 | attachEffectId | 對應 `AttachEffectParam` 的 ID，即 `data/effects.json` 的 `id` |
| +8 | u16 | chanceWeight | 基本**權重**（不是百分比；機率 = 權重 / 剩餘候選權重總和） |
| +10 | s16 | chanceWeight_dlc | **擁有 DLC 時改用這個值**；-1 表示沿用 chanceWeight |

注意：
- 在遺物用的表中，同一張表裡每個詞條只會出現一列，所以 (表 ID, 詞條 ID) 可以唯一對應到一列。
- 對局獎勵表的 `chanceWeight_dlc` 大多有填值。**只改 chanceWeight，對擁有 DLC 的玩家無效**，regtool 會兩個欄位一起寫。

## 2. 哪些表是遺物用的

槽位順序取自 `EquipParamAntique.attachEffectTableId_1..3`：

| 尺寸 | 用到的表 |
|---|---|
| 細膩（1 條） | [j0] |
| 端正（2 條） | [j1, j0] |
| 遼闊（3 條） | [j2, j1, j0] |

### 一般遺物

| 表 ID (j0 / j1 / j2) | 用途 | 遺物 ID | 可抽詞條 |
|---|---|---|---|
| 100 / 200 / 300 | 商店「情景原石」1.02 舊池（無 DLC 版與「DLC 1.02」版原石） | 100–199 | 290 |
| 110 / 210 / 310 | 商店「情景原石」1.03 現行池（DLC 版原石） | 200–299 | 340 |
| 1000000 / 1000001 / 1000002 | 出擊獎勵第 0 組 | 1000xxx | 290（無 DLC）／340（有 DLC） |
| … 100k000 / 100k001 / 100k002 | 出擊獎勵第 k 組（k = 0–9） | 100kxxx | 同上 |

- 10 組獎勵表的**詞條完全相同**，只差在角色專屬詞條的權重：每組替**每個角色各加重 1 條**詞條（共 6～8 條，權重 134，其餘角色詞條 34）；第 7、9 組沒有加重（全部 67）。10 組其實是 5 對完全相同：{0,4}、{1,5}、{2,6}、{3,8}、{7,9}。詳見 [normal-relics.md](normal-relics.md)。
- 依 Smithbox 的事件旗標名稱推論，各組對應不同的夜之王，但哪一組對應哪一位**未確認**。
- 因為各組內容一樣，要強制詞條時**10 組全部一起改**即可，不需要知道對應關係。
- 顏色不影響詞條：同一組的四種顏色共用同一組表。

### 深夜遺物

| 表 ID | 用途 | 可抽詞條 |
|---|---|---|
| **2000000（A 池）** | 需詛咒詞條。1.02 與 1.03 深夜遺物共用 | 49 |
| **2100000（B 池）** | 1.02 深夜遺物（ID 2000000–2003xxx）的不需詛咒詞條 | 277 |
| **2200000（C 池）** | 1.03／DLC 深夜遺物（ID 2010000–2013xxx）的不需詛咒詞條 | 277（無 DLC）／283（有 DLC） |
| **3000000（詛咒）** | 負面詞條，每個 A 槽配 1 條 | 24 |

- 深夜遺物的模板共 15 種：A、AA、AAA、AB、ABB、AAB、B、BB、BBB，加上 C 版的 AC、ACC、AAC、C、CC、CCC。
- 掉落哪種模板由遊戲決定，不在這張 param 裡。
- 推論：深夜模式的出擊掉落是哪一版未知，很可能是 A + C（1.03 系）。Regulation 1.03.1 改掉了推測為出擊獎勵的 ItemTableParam `47200`–`47403` 原本指向 1.02 版遺物的 `itemId`（見 [deep-relics.md §5](deep-relics.md)）。C 池也可透過 DLC 版的「深夜情景原石」取得。不確定時兩版都套用。

### 其他表（不要改）

- 唯一遺物使用固定的單一詞條表（707xxxxxx、10000–19001、6060300–6647500 等），共 192 張，每張只有 1 個詞條。
- 501／505／600–630／808–814／900／999xxxxxx 開頭的表沒有被可取得的遺物引用，是武器或測試用的表。AttachEffectTableParam 也供武器使用（`EquipParamCustomWeapon.attachEffectTableId_1..6`）。Smithbox Upgrader Diffs 中，武器 row 歷來引用的 218 張表都是 808／501／811／814xxxxxx，與本工具改寫的 40 張遺物表沒有交集，所以強制遺物詞條不會影響武器【推論，diff 只涵蓋改動過的 row】。

## 3. 為什麼不能單純「選中的 100、其他全部 0」

1. **抽空會留下空槽。** 若某槽的表已經沒有可抽的列，遊戲會留下空槽或顯示錯誤圖示。玩家手動改表時遇過這個情況，但沒有當機的回報。這樣生出來的遺物不合法（違反 R5／R6），會永久留在存檔裡。
2. **表是共用的。** j0 同時是細膩的第 1 槽、端正的第 2 槽、遼闊的第 3 槽。深夜的 A、B、C、詛咒表則被所有模板的每一個槽共用。
3. **DLC 欄位會覆蓋基本權重。** 見第 1 節。

### regtool 的作法

**一般遺物（結果固定）**：設選擇的詞條為 e1、e2、e3：

| 表 | 寫入 |
|---|---|
| j0 | 只有 e1 = 100，其他 0 |
| j1 | 只有 e2 = 100，其他 0 |
| j2 | 只有 e3 = 100，其他 0 |

結果：細膩 = e1，端正 = e1 + e2，遼闊 = e1 + e2 + e3，每個尺寸都 100%。
- 只選 1–2 條時，多出來的表保留原版權重，只把與所選詞條同 ID 或同 compatibilityId 的列設為 0。這些槽仍會抽出合法的隨機詞條，而且不會搶走所選的詞條。
- 所以 **e1 請放最想要的詞條**。

**深夜遺物（只能高機率）**：

| 表 | 寫入 |
|---|---|
| A 池 | 所選 A 池詞條 = 100；另選「3 − 已選數」個填充詞條 = 1；其他 0 |
| B／C 池 | 同上 |
| 詛咒表 | 同上 |

- 填充詞條取原版最常見、且彼此 compatibilityId 不同的詞條，確保任何模板都不會空槽。
- 模板與所選數量相符時，命中率約 94–98%。
- 若 A 槽有 2 個以上，詛咒和哪個 A 詞條配成一列**無法用權重控制**，因為所有詛咒都共用 3000000 這張表。
- `chanceWeight`（無 DLC）與 `chanceWeight_dlc`（有 DLC）分開計算：每個欄位只給原版在同一個 DLC 狀態下抽得到的詞條權重；所選詞條在某個狀態抽不到時，該欄位維持原版減衝突（隨機但合法）。
- 寫入前會證明兩種 DLC 狀態下每個模板都不會空槽、不會抽到原版抽不到的詞條；也會拒絕「遺物表含內建資料沒有的詞條」（遊戲版本比工具新）與「看起來已被修改過的基準檔」。

## 4. regtool 使用方式

```sh
.venv/bin/python tools/regtool.py info     regulation.bin                    # 檢查結構與各表狀態
.venv/bin/python tools/regtool.py selftest regulation.bin                    # 確認可以完整往返（解密→解壓→重壓→加密）
.venv/bin/python tools/regtool.py dump     regulation.bin --table 110        # 檢視一張表
.venv/bin/python tools/regtool.py export   regulation.bin --out tables.csv   # 匯出所有遺物表，可用 Excel 改權重
.venv/bin/python tools/regtool.py import   regulation.bin --csv tables.csv --out mod/regulation.bin
.venv/bin/python tools/regtool.py set      regulation.bin --table 110 --effect 7000002 --weight 100 --out mod/regulation.bin

# 遺物詞條抽選的核心：一般遺物（出擊獎勵 10 組 + 商店）
.venv/bin/python tools/regtool.py force regulation.bin \
    --effects 7010500,7340000,7000002 --scope normal --out mod/regulation.bin
# 深夜遺物：A 池詞條 + B 池詞條 + 指定詛咒
.venv/bin/python tools/regtool.py force regulation.bin \
    --effects 6001400,6630000 --curses 6820000 --scope deep --out mod/regulation.bin
```

- `--scope` 可用的值：
  - 單一範圍：`shop102`、`shop103`、`reward0`–`reward9`、`deep102`、`deep103`
  - 別名：`shop`、`reward`、`normal`（= shop + reward）、`deep`
- `force` 會先檢查組合是否合法：ID 不重複、compatibilityId 不重複、詞條在該池可抽。
  - 某個池抽不到所選詞條時，該範圍會被略過並顯示警告。例如 1.03 新詞條不在 100／200／300 表中。
  - 未擁有 DLC 時請加 `--no-dlc`。
- `force` 會輸出模擬結果（依遊戲演算法每種遺物抽 2000 次），可用 `--dry-run` 只看結果不寫檔。
- **輸入請一律使用原版 regulation.bin**。若輸入檔已被改過，原版權重會判斷錯誤，工具偵測到可疑狀況時會警告。
- 輸出路徑與輸入相同時，會先自動備份成 `regulation.bin.vanilla.bak`。

### 載入修改後的檔案

- 建議用 [me3](https://github.com/garyttierney/me3)（Mod Engine 3）：把 `regulation.bin` 放進 mod 資料夾，在 profile 中設 `game = "nightreign"`。me3 預設離線，會繞過 EAC，也會阻止遊戲把 regulation 寫進存檔。
- 遊戲每次更新都會換 regulation.bin。更新後要用**新的原版檔**重新產生，不能沿用舊的修改檔，否則會把新版平衡改動還原。

## 4.5 即時修改執行中的遊戲（live-*，僅限 Windows）

這是 Smithbox Param Editor 按 F5（Param Reloader）功能的移植：直接寫入 `nightreign.exe` 的記憶體，**不必覆蓋 regulation.bin**。重開遊戲後就恢復原狀。

- **Smithbox 原始碼**：
  - `Smithbox.Program/Editors/Param Editor/Tools/Memory/ParamReloader.cs`
  - `SoulsMemoryHandler.cs`
  - 偏移檔 `Smithbox.Data/Assets/PARAM/NR/Param Reloader/1_3_3_0.json`
- **流程**：
  1. 在主模組中搜尋特徵碼 `48 8B 0D ?? ?? ?? ?? 45 33 C0 41 8D 50 01 E8`，解出 RIP 相對位址，得到 param 倉庫。
  2. 追指標：`+0x34D8` → `+0x80` → `+0x80`，得到 AttachEffectTableParam 在記憶體中的位置。
  3. 記憶體中的格式與 regulation.bin 相同：列數在 `+0xA`，列標頭從 `+0x40` 起、每列 `0x18` bytes。
- **需求**：
  - Windows 版 Python（加上 `zstandard`、`cryptography`），與遊戲在同一台電腦。
  - 遊戲以**關閉 EAC** 的方式執行（例如 me3）。OpenProcess 被拒時，以系統管理員身分執行。
  - Smithbox 本身在 Linux 上也會停用這個功能（`UnixPlatform` 設定 `GameMemory: false`）。
- **EAC 檢查**（`nrrelic/eac.py`）：每次即時操作前，先只透過 Windows 服務管理員與程序清單檢查 EAC，**完全不碰觸 `nightreign.exe`**：
  - `EasyAntiCheat_EOS`／`EasyAntiCheat` 服務是否在執行；
  - `EasyAntiCheat_EOS.exe`、`EasyAntiCheat.exe`、`start_protected_game.exe` 程序是否存在；
  - `nightreign.exe` 是否由 `start_protected_game.exe` 啟動。

  任一成立就拒絕操作並顯示診斷，因為「向受 EAC 保護的遊戲要求讀寫權限」這個動作本身就可能被偵測。同時開著其他使用 EAC 的遊戲時也會被擋下。「遊戲&EAC狀態偵測」與 `regtool eac` 會顯示完整診斷。Nightreign 實際使用的 EAC 服務名稱為【推論】，以實機診斷結果為準。
- **安全檢查**：寫入前會先比對記憶體中**每一列的 row ID 與 attachEffectId** 是否都和基準檔一致，有任何不同就不寫。所以偏移錯誤或版本不符時，不會寫到錯的記憶體。

```sh
python tools/regtool.py live-info    "C:\...\Game\regulation.bin"
python tools/regtool.py live-force   "C:\...\Game\regulation.bin" --effects 7010500,7340000,7000002 --scope normal
python tools/regtool.py live-dump    "C:\...\Game\regulation.bin" --table 1000002
python tools/regtool.py live-restore "C:\...\Game\regulation.bin"
```

- 基準檔請用遊戲目前載入的**原版** regulation.bin。
- 每次執行 `live-force`，遊戲中所有遺物表都會設成「原版 + 這次的選擇」，前一次的修改會被覆蓋，不會殘留。
- 遊戲更新後若找不到特徵碼，可用新版 Smithbox 的偏移檔：`--offsets ".../Param Reloader/x_x_x_x.json"`。

## 5. 風險

- 本機**沒有實際的 regulation.bin 可測試**。目前程式碼依 Smithbox 原始碼移植，並用「由 CSV 重建的模擬檔」測試。**第一次請先在真檔上跑 `info` 和 `selftest`。**
- 線上風險：遊戲有 Kernel 級 EAC。社群有人說「改 regulation 會被標記」，也有人說離線改完再上線沒事，說法互相矛盾。產生非法遺物（空槽、跨池詞條）一定有風險。**請只在離線環境使用，上線前換回原版檔。**
- 推論、未經實機驗證的部分：
  - 遊戲在抽空時的確切行為。
  - 各組出擊獎勵對應哪位夜之王。
  - 深夜模式掉落是否完全不會用到 C 池。

## 6. 來源

- 本機 Smithbox：
  - `Reference/Smithbox/src/Smithbox.Data/Assets/PARAM/NR/`：Defs、Param Annotations（ATTACHEFFECT_TABLE_PARAM_ST、EQUIP_PARAM_ANTIQUE_ST）、Row Names（ShopLineupParam、ItemTableParam）、Upgrader Diffs
  - SoulsFormats：`SFUtil.cs`、`DCX.cs`、`BND4.cs`、`Param.cs`
- [goblock2021/RelicPicker](https://github.com/goblock2021/RelicPicker)：做法是 chanceWeight=0、chanceWeight_dlc=-1，目標列設為 1
- [dremary/Night-vassal](https://github.com/dremary/Night-vassal)：Python NR regulation 讀寫，深夜遺物改為重新指向單詞條表（AGPL-3.0，本專案未複製其程式碼）
- [imcczz779900/nightreign-relic-mcp](https://github.com/imcczz779900/nightreign-relic-mcp)
- [eldenring.wiki.gg Nightreign:Relics](https://eldenring.wiki.gg/wiki/Nightreign:Relics)（1.03 後商店有新舊兩種原石）
- [Nexus：手動改表指南的留言](https://www.nexusmods.com/eldenringnightreign/mods/393?tab=posts)（抽空留下空槽的回報；僅透過搜尋摘要讀到）
- [me3 文件](https://github.com/garyttierney/me3)；原版 regulation 封存：[SoulsMods NR Regulation Archive](https://soulsmods.com/mods/cmksprhak00gg09l4pzncp22q/nr-regulation-archive)（收錄到 1.03.4）
