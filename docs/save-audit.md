# 存檔中的遺物：讀取方式與非法條件

> 整理日期：2026-12-05（§4 遊戲內組合：2026-12-06）。對應程式：`nrrelic/savefile.py`（讀取存檔，唯讀）、`nrrelic/audit.py`（逐件檢查），介面在「存檔檢查」分頁與遺物庫。
> 標示說明：**【確認】** 來自遊戲參數表（`data/raw/Param/*.csv`）、官方公告，或以真實存檔驗證過；**【推論】** 是依資料或社群工具推導、本專案尚未用真實存檔驗證。
> 存檔格式來自社群工具的原始碼互相比對（§1），並於 2026-12-05 由作者在 Windows 上以真實存檔驗證：角色欄位、名稱、遺物數量正確，正常取得的遺物沒有誤判【確認】。武器紀錄長度（§1.2）沒有被單獨驗證。單元測試用的是 `tests/save_fixture.py` 產生的合成存檔，只能證明讀寫兩端一致。
> 詞條本身的規則（可抽池、互斥、排序、詛咒）見 [relic-rules.md](relic-rules.md)；本文件只說明存檔怎麼讀，以及**詞條組成和排序以外**還有哪些情況會讓遺物不合法。

---

## 0. 重點摘要

1. 檢查只讀取存檔，**不會寫入**。存檔格式取自 4 個社群工具，它們在金鑰、容器、遺物紀錄的位置上完全一致，並已用真實存檔驗證【確認】（§1）。
2. 詞條以外，**有遊戲資料可證明**的非法條件只有這幾種（§3.1）：遺物 ID 不存在或是測試／收藏紀錄用的 row、唯一遺物的固定詞條被改、唯一遺物多帶負面詞條、詞條 ID 不存在。
3. 唯一遺物重複持有：社群檢查器判非法。但官方確認 2070「安定者的遺志」在 1.03.2 以前可因 bug 重複取得，所以本工具對 2070 只給警告【確認】（§3.2）。
4. 常被提到但**找不到證據**的條件（§3.3）：沒有 DLC 卻持有 DLC 詞條、尚未解鎖深夜模式卻持有深夜遺物、遺物數量上限、顏色／尺寸與 ID 不符、伺服器端偵測。沒有任何檢查器能從存檔判斷前兩項；也**沒有找到任何因遺物被封鎖的具體回報**。
5. 所有已知的社群檢查器都只是作者依參數表寫的靜態規則，**沒有一條經過遊戲或伺服器行為證實**。本工具的結果同樣只供參考。

---

## 1. 存檔格式【確認】（真實存檔驗證；武器紀錄長度除外）

存檔位置：`%APPDATA%\Nightreign\<SteamID64>\NR0000.sl2`（無縫連線 mod 為 `.co2`，格式相同）。

### 1.1 容器與加密

| 項目 | 內容 |
|---|---|
| 容器 | BND4。`"BND4"` @0，項目數 u32 @12，表頭長 0x40；每個項目表頭 32 B，從 0x40 開始，前 8 B 是 `40 00 00 00 FF FF FF FF`，大小 u32 @+8、資料位置 u32 @+16 |
| 項目 | `USERDATA_00`～`09` 是 10 個角色欄位，`USERDATA_10` 是共用設定（含 Steam ID 與欄位啟用旗標） |
| 加密 | 每個項目：前 16 B 是 IV，其餘是 AES-128-CBC 密文；金鑰 `18 f6 32 66 05 bd 17 8a 55 24 52 3a c0 a0 c6 09`（4 個工具相同） |
| 校驗 | 明文最後 28 B = 16 B MD5 ＋ 12 B 填充；MD5 涵蓋明文 `[4 : 長度−28]`。本工具會檢查並在不符時提醒，但不因此判遺物非法 |
| 欄位啟用 | `USERDATA_10` 中 `27 00 00 'FACE'` 標記往前 61 B 起的 10 個位元組（0／1）。找不到時改以「有名稱或有遺物」判斷 |

### 1.2 角色欄位內的遺物

| 區段 | 內容 |
|---|---|
| 物品狀態表 | 從明文 0x14 開始，5120 筆、長度不固定的紀錄；長度由第一個 u32（handle）的最高 4 位元決定：`0xC` 遺物 80 B、`0x9` 防具 16 B、`0x8` 武器 88 B（cetusk、HogChampTV 寫 80 B，工具間**不一致**，本專案未單獨驗證【推論】）、其他（含空紀錄）8 B |
| 遺物紀錄（80 B） | handle u32 @0；物品 ID u32 @4（**`& 0xFFFFFF` = `EquipParamAntique` 的 row ID**，最高位元固定為 1）；正面詞條 u32 @0x10／0x14／0x18；負面詞條 u32 @0x38／0x3C／0x40。空詞條為 `0xFFFFFFFF`（部分工具也把 0 當空） |
| 角色名稱 | 狀態表結尾 ＋ 0x94，UTF-16LE，最多 16 字 |
| 背包清單 | 名稱 ＋ 0x5B8 是數量 u32，接著 3065 筆 × 14 B：handle u32、數量 u32、取得序號 u32、最愛 u8、新物品 u8 |

- 背包清單才代表「目前持有」。賣掉或分解後，狀態表中可能留下舊紀錄；sganggs 把不在背包清單中的紀錄視為殘留並略過，本工具相同，只在畫面上列出殘留筆數。
- 武器紀錄大小的分歧：本工具兩種都試，取「狀態表中的遺物 handle 在背包清單中對到最多」的那一種。
- 負面詞條 i 對應正面詞條 i（依列配對），見 [deep-relic-curses.md §4.3](deep-relic-curses.md)。
- 存檔中**沒有**顏色、尺寸、深夜與否的欄位：這些都由遺物 ID 查 `EquipParamAntique` 得到【推論】（4 個工具的紀錄版面都沒有這類欄位）。所以「顏色／尺寸與 ID 不符」在存檔中無法表示，也就無從檢查。

---

## 2. 本工具的檢查項目

逐件檢查（`audit.audit_relic`）。「錯誤」= 判為不合法；「警告」= 列出但不算不合法。

| # | 檢查 | 等級 | 對應規則 |
|---|---|---|---|
| S1 | 遺物 ID 存在於 `EquipParamAntique` 且是遊戲會發放的 row（排除 1–20、6000000–7999999 等測試／道具 row 與不存在的 ID） | 錯誤 | [unique-relics.md §7](unique-relics.md) |
| S2 | 遺物 ID 不在 20000–30035（收藏紀錄用 row，抽取表 1 不存在） | 錯誤 | 同上【確認】 |
| S3 | 每個詞條 ID 都存在 | 錯誤 | — |
| S4 | 唯一遺物：正面詞條**集合**等於固定詞條（不比較順序）；沒有負面詞條 | 錯誤 | U3、U4 |
| S5 | 唯一遺物在同一角色欄位重複持有；2070 只警告 | 錯誤／警告 | U6 |
| S6 | 空槽只能在最後；正面詞條數 = 遺物尺寸 | 錯誤 | R5 |
| S7 | 正面欄位沒有負面詞條；負面欄位沒有正面詞條 | 錯誤 | R6 |
| S8 | 一般遺物：詞條在對應池內。1.02 商店（100–199）用表 100（290 條）；1.03 商店（200–299）與出擊獎勵用含 DLC 的 340 條；不能有負面詞條 | 錯誤 | R1、R6 |
| S9 | 深夜遺物：詞條在 A∪B∪C 任一池；第 i 列若是只在 A 池的詞條就必須有負面詞條，不在 A 池的詞條不能有負面詞條；負面欄位有值但正面欄位是空的 → 錯誤 | 錯誤 | R1、R6（sganggs 的按列配對） |
| S10 | 深夜遺物版本：1.02 深夜遺物出現只在 C 池的詞條，或 1.03 深夜遺物出現只在 B 池的詞條 | 警告 | [deep-relics.md §6](deep-relics.md)（alfizari 的「嚴格非法」；遺物 ID 與實際模板不一定一致，所以只警告） |
| S11 | 正負詞條合計不重複、`compatibilityId` 不重複（-1 除外） | 錯誤 | R2、R3 |
| S12 | 正面詞條依 `(sortId, ID)` 升序（唯一遺物不檢查） | 錯誤 | R4 |

不知道玩家是否擁有 DLC，所以出擊獎勵一律用含 DLC 的權重判斷（見 [normal-relics.md](normal-relics.md) N3）。深夜遺物也不依遺物 ID 的 param 模板判斷（真實存檔反例 2013212，見 [deep-relics.md §6](deep-relics.md)）。

---

## 3. 詞條組成與排序以外的非法條件（網路調查結果）

調查範圍：alfizari 存檔編輯器（`src/relic_checker.py`、`src/globals.py`、issue #41、#89）、sganggs 檢查器 README、yk23311 編輯器（`domain/rules.py`、README）、Steam 討論區。Nexus mod 551 頁面無法讀取（HTTP 403），Reddit 無法抓取，Doublemoses 的 README 不存在，所以沒有涵蓋。

### 3.1 有遊戲資料支持

| 條件 | 誰會檢查 | 依據 |
|---|---|---|
| 遺物 ID 不在 100–2013322 | alfizari `INVALID_ITEM`、sganggs | param 中這個範圍外只有測試／道具 row【確認】 |
| 遺物 ID 在 20000–30035 | alfizari `IN_ILLEGAL_RANGE`、sganggs（「作弊器常用 ID 區段」） | 這些 row 的抽取表 1 不存在，遊戲不會發放【確認】 |
| 範圍內但不存在的 ID（例：2101–9999） | 本工具 | 不在 `EquipParamAntique` 中【確認】 |
| 唯一遺物的固定詞條被修改、或帶負面詞條 | sganggs（宣稱以真實存檔交叉驗證）、alfizari（依表） | 唯一遺物每張表只有一個詞條【確認】 |
| 詞條 ID 不存在 | yk23311（unknown effect）、本工具 | 不在 `AttachEffectParam` 中【確認】 |

### 3.2 社群檢查器的規則，遊戲行為未證實

| 條件 | 來源 | 說明 |
|---|---|---|
| 同一唯一遺物重複持有 | sganggs（略過不在背包清單中的殘留紀錄） | 官方 1.03.2 patch notes：2070「安定者的遺志」以前可因 bug 重複取得，修正後裝備多件只有一件生效；DLC 的特定唯一遺物「只能取得一次」【確認】。其他唯一遺物能否重複取得【推論】 |
| 深夜遺物的詞條不在「該 ID 版本」對應的池（strict invalid） | alfizari `is_strict_invalid()` | 不是 enum 中的非法原因，只是額外提示；本工具列為警告 |
| 有詛咒槽卻沒有負面詞條（`CURSE_SLOT_UNNECESSARY`） | alfizari | 依遺物 ID 的模板判斷，與真實存檔反例 2013212 衝突；本工具不採用 |
| 修改 1.02 以前取得的遺物會被標記 | yk23311 README | 沒有來源，未證實 |
| 在販賣選單無法選取的遺物（唯一遺物）若被修改，「帳號會被標記」 | yk23311 README | 沒有來源，未證實 |

### 3.3 常被提到、但找不到證據

| 條件 | 調查結果 |
|---|---|
| 沒有 DLC 卻持有 DLC 詞條 | 沒有任何檢查器實作；alfizari issue #89（2026-01）反而是把 DLC 角色詞條誤判為非法的 bug，已修正。存檔中看不出玩家是否擁有 DLC |
| 尚未解鎖深夜模式卻持有深夜遺物 | alfizari README：目前無法偵測深夜模式解鎖狀態，只建議先在遊戲中解鎖 |
| 遺物數量上限 | 沒有找到任何上限的說明或檢查；格式上背包清單最多 3065 筆、狀態表 5120 筆【推論】 |
| 顏色／尺寸與 ID 不符 | 存檔沒有這些欄位（§1.2），無法表示 |
| 伺服器端偵測、封鎖 | 只有編輯器的通用警語（「線上使用修改過的存檔可能被封鎖」），沒有找到任何附日期的具體封鎖或標記回報 |
| 誤判案例 | alfizari issue #41（2025-12）：未修改的 2011「爵的暗夜」與 3 件 1520「遼闊的水滴情景」被標紅；維護者回覆檢查器「很基本」，只偵測黑名單詞條、重複詞條與同效果不同等級 |

### 3.4 本工具未檢查、仍不確定的部分

- 物品 ID 最高位元（`0x80000000`）以外的旗標、紀錄中 @0x08、@0x0C、@0x44 的欄位用途。
- 背包清單與狀態表之間的其他一致性（重複 handle、取得序號重複等）會不會讓遊戲判定異常。
- 唯一遺物在存檔中的詞條順序（[unique-relics.md](unique-relics.md) §10），所以 S12 不套用在唯一遺物。

---

## 4. 遊戲內的遺物組合與目前裝備【確認】（2026-12-06 真實存檔驗證）

對應程式：`nrrelic/savefile.py` `parse_loadouts`、`nrrelic/audit.py` `save_presets`；介面在遺物庫的「存檔組合」分頁，只能檢視；可把單件遺物或整組複製到自訂組合，或匯出。

**來源只有一個**：alfizari 存檔編輯器 `src/vessel_handler.py:256-405`（MIT，commit 0d2ad14，2026-06-05）。Aaryam-S/Nightreign-Relic-Manager `relic_parser.py:189-247` 讀取同一區塊，但它的 README 寫明格式知識來自 alfizari，不能算獨立驗證。其他 4 個工具（sganggs、cetusk、HogChamp、yk23311）都沒有讀這個區塊；yk23311 的「Preset」是它自己存在 JSON 的詞條模板，與存檔無關。只採用事實，程式碼為本專案自行撰寫。

| 部分 | 格式（解密後的角色欄位） |
|---|---|
| 起點 | 搜尋 20 bytes 標記 `C2 00 03 00 00 2C 00 00 03 00 0A 00 04 00 46 00 64 00 00 00`，區塊從標記之後開始。**沒有已知的固定位移**，也不知道標記的意義 |
| 角色 | 10 × 120 B：`u8` 角色（1–10＝追蹤者…送葬者，與 `AntiqueStandParam.heroType` 相同，見 [effect-mechanics.md](effect-mechanics.md)）、`u8` 目前組合索引（0xFF＝無）、2 B、`u32` 目前容器，之後是 4 個全角色通用容器的 28 B 紀錄（每個角色各有一份） |
| 容器紀錄 | 28 B：`u32` 容器 ID（`AntiqueStandParam` row）＋ 6 × `u32` 遺物 handle（0–2 一般槽、3–5 深夜槽；0＝空）；角色專屬容器的紀錄一筆接一筆，直到容器 ID 為 0（4 B） |
| 組合 | 最多 100 × 80 B：`u8` 使用中（1）、`u8` 角色（0＝空位）、1 B 不明、`u8` counter（0＝最新）、名稱 UTF-16LE 36 B（最多 18 字）、4 B、`u32` 容器 @44、6 × `u32` handle @48、`u64` @72（來源作者也不確定，推測是時間戳） |

- **目前裝備**：存檔裡沒有另外的「已裝備」區塊；目前裝備的遺物就是角色「目前容器」那筆容器紀錄裡的 6 個 handle（來源的「套用組合」也是把組合的 handle 複製進該容器紀錄，`vessel_handler.py:700-711`）。本工具因此不使用「目前組合索引」，而是比對容器與 6 個 handle，相同時在組合名稱後標「（裝備中）」。
- **組合清單的結尾**：照來源的作法，讀到第二筆 counter＝0 的紀錄就停止（來源註明偶爾有有效組合排在第一個 0 之後）。角色值大於 10 時視為格式不符，放棄讀取組合，只顯示原因，不影響遺物清單與存檔檢查。
- handle 對不到背包中的遺物（例如已賣掉）時，該格顯示為空，並提示件數。

2026-12-06 作者在 Windows 上以真實存檔對照遊戲畫面，確認各角色目前裝備、組合名稱與數量、每個組合的容器與遺物都正確【確認】。仍未確認：標記與區塊的位置關係、counter 與停止條件（組合很多或刪除過組合時）、100 筆上限、@2 與 @72 的欄位意義【推論】。

---

## 5. 來源

- 存檔格式：[alfizari/Elden-Ring-Nightreign-Save-Editor](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor)（MIT；`src/packer/_pc.py`、`src/inventory_handler.py`、`src/globals.py`）、[Aaryam-S/Nightreign-Relic-Manager](https://github.com/Aaryam-S/Nightreign-Relic-Manager)（MIT；`save_io.py`、`relic_parser.py`）、[sganggs/nightreign-relic-checker](https://github.com/sganggs/nightreign-relic-checker)（GPL-3.0；`macos/Sources/RelicCore/SaveFile.swift`、`RelicAudit.swift`）、[cetusk/ERN_RelicForge](https://github.com/cetusk/ERN_RelicForge)（MIT；`src/relic_parser.py`）、[HogChampTV/nightreign-relic-optimizer](https://github.com/HogChampTV/nightreign-relic-optimizer)（`src/engine/save-parser.js`）。只採用事實（位移、常數），程式碼為本專案自行撰寫。
- 非法條件：alfizari `src/relic_checker.py`（`InvalidReason`）、[issue #41](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor/issues/41)、[issue #89](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor/issues/89)；sganggs README〈存檔檢查的校驗項〉；[yk23311/Nightreign-Relic-Editor](https://github.com/yk23311/Nightreign-Relic-Editor)（`nightreign_relic_editor/domain/rules.py`、README）。
- 遊戲內組合與目前裝備（§4）：alfizari `src/vessel_handler.py`（MIT，commit 0d2ad14）；Aaryam-S `relic_parser.py:189-247`（MIT，commit 02dccb4，格式取自 alfizari）。
- 官方：[ELDEN RING NIGHTREIGN 1.03.2 patch notes](https://www.bandainamcoent.com/news/elden-ring-nightreign-patch-notes-version-1-03-2)。
