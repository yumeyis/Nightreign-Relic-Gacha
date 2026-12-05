# 黑夜君臨（ELDEN RING NIGHTREIGN）遺物詞條：生成、排列與合法規則

> 整理日期：2026-12-04。資料版本：Regulation 1.03.4（App 1.03.2，2026-01-15）+ DLC「The Forsaken Hollows」（param dump 取自 2026-10 的社群工具）。之後的 Regulation 1.03.5（2026-03-31 hotfix）沒有改動任何遺物相關 param，所以與目前最新版等價【確認】（見 [data/raw/SOURCES.md](../data/raw/SOURCES.md)）。本文的「1.02／1.03」指遊戲版本；regulation 版號另外標明。
> 規則以遊戲 param（`EquipParamAntique` / `AttachEffectParam` / `AttachEffectTableParam`）為準，並與多個社群合法性檢查器互相比對過，見文末〈來源〉。
> 遺物與詞條中英文清單見 [relic-list.md](relic-list.md)，機器可讀資料見 `data/`。
> 本文件是**總覽**；各主題的完整規則與機制：
>
> | 文件 | 內容 |
> |---|---|
> | [normal-relics.md](normal-relics.md) | 一般遺物（商店情景原石、出擊獎勵）：來源、ID 編碼、各槽的表與權重、10 組獎勵、DLC 權重、機率 |
> | [deep-relics.md](deep-relics.md) | 深夜遺物的正面詞條：A／B／C 池、模板、1.02／1.03、DLC、嚴格非法、機率 |
> | [deep-relic-curses.md](deep-relic-curses.md) | 深夜遺物的負面詞條（詛咒）：配對規則、24 條清單、機率 |
> | [unique-relics.md](unique-relics.md) | 唯一／固定詞條遺物與非法 ID 範圍 |
> | [effect-mechanics.md](effect-mechanics.md) | 詞條機制：完整互斥組目錄、sortId、不可疊加組（exclusivityId）、角色限定、容器顏色槽 |
> | [relic-tables.md](relic-tables.md) | 抽取表目錄、強制詞條的作法、regtool／選擇器的使用 |
| [save-audit.md](save-audit.md) | 從存檔讀取遺物、「存檔檢查」分頁的檢查項目，以及詞條組成與排序以外的非法條件 |

---

## 0. 一句話總結

一件「隨機生成」的遺物，要合法須同時滿足以下條件：

1. 每條詞條都在該遺物對應的抽取池中，且權重大於 0。
2. 詞條 ID 不重複。
3. `compatibilityId` 不重複（同一「互斥組」最多一條）。
4. 詞條依 **`sortId`（= effectSortId）升序、同值再依詞條 ID 升序** 排列。
5. 詞條數等於遺物尺寸（細膩 1／端正 2／遼闊 3）。
6. 深夜遺物：A 池詞條必須在同一列配一條負面詞條（詛咒），非 A 池詞條不得帶負面詞條，負面詞條只能來自詛咒池。

my-missy.com 的檢查器實作第 2、3、4 條，外加「不可含 Boss 專屬或未實裝詞條」。這份黑名單**不等於**第 1 條：被它標記的詞條確實都抽不到，但它仍把 59 條抽不到的正面詞條和 5 個 param 中不存在的負面詞條 ID 當成可用，所以比第 1 條寬鬆【確認】（見 §5）。

---

## 1. 遺物的基本屬性

| 屬性 | 值 | 說明 |
|---|---|---|
| 顏色 `relicColor` | 0 火燃 Burning（紅）、1 水滴 Drizzly（藍）、2 光耀 Luminous（黃）、3 幽靜 Tranquil（綠） | 決定能放進容器（Vessel）的哪個槽。**對一般隨機遺物，顏色不影響可抽的詞條**（四色共用同一組表）。 |
| 尺寸 | 細膩 Delicate = 1 條、端正 Polished = 2 條、遼闊 Grand = 3 條 | 等於 `attachEffectTableId_1..3` 中非 -1 的數量。 |
| 深夜遺物 `isDeepRelic` | 0/1 | 深夜（Deep of Night）模式取得，只能放進深夜專用槽；額外有詛咒表 `attachEffectTableId_curse1..3`。 |
| 唯一遺物 | — | 詞條固定（每張表只有一個詞條），**修改即非法**。數量最多的是小罐子商店、收藏家告示牌販售的固定詞條情景遺物（1000–1920）；另有首次擊敗夜之王的「○○的黑夜／暗夜」（2000–2100）與角色回憶遺物（10000–19051）等，見 [unique-relics.md](unique-relics.md)。 |

### 遺物 ID 區段

區段取自 alfizari 存檔編輯器的 `RELIC_GROUPS`，並已用本專案的 param 資料核對。

| 區段 | 種類 |
|---|---|
| 100–199 | 商店遺物（1.02 舊池，表 100/200/300；實際只用到 100–135） |
| 200–299 | 商店遺物（1.03 現行池，表 110/210/310；實際只用到 200–235） |
| 1000–2100、10000–19999 | 唯一遺物（固定詞條） |
| **20000–30035** | **收藏紀錄用的代表 row（ID ＝ 自己的 `sortId_unk`）。抽取表 1 不存在【確認】，遊戲不會發放，作弊器常用 → 一律非法**；用途是收藏紀錄【推論】（Smithbox `EQUIP_PARAM_ANTIQUE_ST` 的 `sortId_unk` 註解：Collection Entry ID） |
| 1000000–1009999 | 對局獎勵遺物（隨機），表 `100k00j` |
| 2000000–2009999 | 深夜遺物（1.02 版） |
| 2010000–2019999 | 深夜遺物（1.03／DLC 版） |
| 1–20、6000000–7999999 | 測試／道具 row → 非法。整體合法上下界是 100–2013322（與 alfizari 的範圍一致，已用 param 核對） |

---

## 2. 相關 param 欄位

### `AttachEffectParam`（詞條本體，ID 即詞條 ID）

| 欄位 | 用途 |
|---|---|
| `compatibilityId` | **互斥組**。生成時，表中若有詞條與已抽到的詞條同組就跳過，所以同組詞條不會同時出現在一件遺物上。`-1` = 不限制（一般池中沒有任何詞條是 -1）。 |
| `effectSortId`（舊 paramdef 叫 `overrideEffectId`，本專案匯出為 `sortId`） | **排列鍵**。遺物上的詞條依此值由小到大排列，同值再依 row ID 由小到大。 |
| `exclusivityId` | **不可疊加組**，與合法性無關。同一角色裝備的多件遺物中，同組詞條只有第一條生效。 |
| `overrideBaseEffectId` | 同一效果的不同等級（+1/+2/+3）在狀態列合併顯示。 |
| `allowWylder` … `allowUndertaker` | 該詞條對哪些角色生效。角色專屬詞條（【追蹤者】…）只對該角色生效，但仍可在任何遺物上抽到。 |
| `attachTextId` | 指向 `AttachEffectName` 文字（中英名稱）。 |

### `EquipParamAntique`（遺物）

`relicColor`、`isDeepRelic`、`attachEffectTableId_1..3`（正面詞條抽取表）、`attachEffectTableId_curse1..3`（負面詞條抽取表，只有深夜遺物會用）。

### `AttachEffectTableParam`（抽取表）

同一 ID 的多列構成一張表，每列包含 `attachEffectId`、`chanceWeight`（基本權重）、`chanceWeight_dlc`（擁有 DLC 時改用此權重，-1 = 沿用基本權重）。**權重 ≤ 0 = 不會被抽到**，例如 Boss 專屬詞條或未實裝詞條。

---

## 3. 遊戲生成遺物的流程（Gacha 模擬的依據）

```
for slot in 1..size:                       # 依 attachEffectTableId_1 → _2 → _3
    table = 該槽的抽取表
    候選 = table 中 權重>0 且
           詞條ID 未被抽過 且
           compatibilityId 未被抽過（-1 除外）的項目
    依權重加權隨機抽 1 條                     # 機率 = weight / 剩餘候選權重總和
if 深夜遺物:
    對每個有 curse 表的槽，從詛咒池（3000000）抽 1 條負面詞條，同樣排除已抽到的 ID／compatibilityId
最後把正面詞條依 (sortId, ID) 升序排序；負面詞條跟著它所屬的正面詞條（同一列配對）
```

重點：

- **每個槽位的權重不同。** 例如遼闊遺物的三張表是 `1000002 / 1000001 / 1000000`。「生命力＋３」在這三張表的權重分別是 92 / 72 / 52（總權重約 9,830）。所以用同一個池均勻抽樣不等於真實機率。
- 合法性只看「可能出現」，不看機率。檢查器可以直接把各槽的池取聯集。對一般遺物，三張表的「可抽集合」完全相同，只有權重不同。
- 擁有 DLC 時改用 `chanceWeight_dlc`。對局獎勵表的可抽詞條在沒有 DLC 時是 290 條，有 DLC 時是 340 條。商店 1.03 表（110/210/310）固定為 340 條。
- 顏色與尺寸由掉落表（ItemLotParam／商店）決定，不在上述三個 param 內。本專案目前**沒有**這部分資料。Gacha 若要模擬顏色與尺寸機率需另外取得，或先用均勻分佈代替。

---

## 4. 合法性規則（逐條）

### R1 詞條必須在可抽池內（權重 > 0）

| 遺物種類 | 可抽池 | 數量 |
|---|---|---|
| 一般（對局獎勵／商店 1.03） | 表 110 或 `100k00j`（四色相同） | **340**（含 DLC） |
| 一般（1.02 舊池：無 DLC 版與「DLC 1.02」版情景原石；另外，沒有 DLC 時出擊獎勵也只抽得到這 290 條） | 表 100／200／300 | 290 |
| 深夜 A 池（需詛咒） | 表 2000000 | 49 |
| 深夜 B 池（1.02 深夜，無詛咒） | 表 2100000 | 277 |
| 深夜 C 池（1.03 深夜，無詛咒） | 表 2200000 | 283（含 DLC 權重） |
| 負面詞條（詛咒） | 表 3000000 | 24 |

my-missy 標示為「Boss 專屬詞條」或「未實裝」的詞條，在這些表中確實權重為 0 或不在表內；但**反過來不成立**：它沒有標記的詞條中，仍有 59 條抽不到（見 §5）。

### R2 詞條 ID 不可重複

同一條詞條不能出現兩次。生成時已抽過的 ID 會被排除。

### R3 `compatibilityId` 不可重複（互斥組）

同一 `compatibilityId` 在一件遺物上最多出現一次。深夜遺物的 6 條（3 正 + 3 負）共用同一個檢查集合。常見互斥組：

| compatibilityId | 內容（例） | 數量（一般池） |
|---|---|---|
| 100 | 所有「提升○○攻擊力」類（物理／屬性／武器種類攻擊力…） | 74 |
| 900 | **角色專屬詞條**【追蹤者】【女爵】…（36 條）＋ 2 條圖騰碑石相關，一件遺物最多 1 條 | 38 |
| 300 | 出擊時改變武器戰技（輝劍圓陣、炎擊…） | 30 |
| 6630000 | 透過潛在能力，能比較容易找到○○ | 32 |
| 7340000 / 7350000 | 以○○攻擊時，恢復 HP／FP | 24 / 24 |
| 800 | 強化○○的魔法／禱告 | 14 |
| 200 | 出擊時的武器附加○○屬性（即維基所說「最多一條改變起始武器屬性的詞條」） | 7 |
| 7000000 等 | 生命力＋1／＋2／＋3（同屬性不同等級互斥） | 各 3 |
| 單成員組 | 組內只有自己，等同只與自己互斥 | 57（其中 34 組在所有池都只有自己；另 23 組在深夜池還有＋1／＋2 等成員） |

> 上表只列常見的組。一般、深夜、詛咒池共 497 條可抽詞條、116 個互斥組，**完整目錄**見 [effect-mechanics.md §1](effect-mechanics.md)。值得注意：同一效果的一般池版本與深夜池的＋1／＋2 版本屬於同一組（例如 7002600），不能同時出現。

### R4 排列順序：`(sortId, ID)` 升序

遺物上的詞條**必須**依 `sortId` 由小到大排列，`sortId` 相同時再依詞條 ID 由小到大。一般池的 `sortId` 只有以下幾種：

| sortId | 類別 | 例 |
|---|---|---|
| 1 | 角色專屬詞條（36 條）＋ 圖騰碑石／防禦成功恢復 HP（3 條） | 【追蹤者】發動絕活時，能燃起火焰、蔓延周圍 |
| 10 | 武器種類相關（裝備 3 把以上、提升○○的攻擊力、以○○攻擊時恢復…） | 以短劍攻擊時，恢復ＨＰ |
| 100 | 一般效果（攻擊力、潛在能力…） | 透過潛在能力，能比較容易找到短劍 |
| 101 | 特例（僅 1 條） | 使出致命一擊時，能獲得盧恩 |
| 1000 | 帶數值／等級的效果（能力值、屬性攻擊力、減傷率、抗性…） | 生命力＋３、提升火屬性攻擊力＋１ |

示例：抽到「生命力＋３（7000002, sortId 1000）」「以短劍攻擊時，恢復ＨＰ（7340000, 10）」「【追蹤者】…（7010500, 1）」三條，合法的顯示順序是 7010500 → 7340000 → 7000002。

- 空槽排在最後。存檔中的空值為 `-1`、`0` 或 `4294967295`。
- my-missy 的寫法：`overrideEffectId 為 null 時排在數值詞條之後，並按 ID 升序`。他們的資料把沒有 sortId 的詞條設為 null 並排在最後。

### R5 詞條數 = 遺物尺寸

細膩 1 條、端正 2 條、遼闊 3 條。槽位的抽取表為 -1 時該槽必須為空，表不為 -1 時該槽必須有詞條。

### R6 深夜遺物的負面詞條（詛咒）規則

> 完整規則、配對機制、24 條負面詞條清單與機率見 **[deep-relic-curses.md](deep-relic-curses.md)**。

深夜遺物的 param 模板（A = 2000000 需詛咒，B = 2100000，C = 2200000）：

| 尺寸 | 1.02 深夜 | 1.03 深夜 |
|---|---|---|
| 1 | A、B | A、C |
| 2 | AA、AB、BB | AA、AC、CC |
| 3 | AAA、AAB、ABB、BBB | AAA、AAC、ACC、CCC |

規則：

- **只存在於 A 池（不在 B/C 池）的詞條 = 「需詛咒」詞條**，共 49 條，例如深夜版的「提升物理攻擊力＋３／＋４」。它在同一列必須搭配 1 條負面詞條。
- 不需詛咒的正面詞條**不得**帶負面詞條，負面詞條只能來自詛咒池 3000000（24 條）。
- 負面詞條數量 = 遺物上 A 池詞條的數量，所以：負面詞條數量 ≥ 需詛咒的正面詞條數量，而且 ≤ 3 − 不需詛咒（B／C 池）的正面詞條數量；負面詞條之間同樣適用 R2、R3。選擇器只指定部分詞條時，負面詞條可以比所選的需詛咒詞條多（多出的配在隨機 A 池詞條上），上限為 3 − 已選 B／C 池詞條數。
- 排序時，負面詞條跟著它配對的正面詞條移動，**依列配對**。因為排序後槽位會打亂，param 中模板的槽順序不等於存檔中的順序。alfizari 依遺物 ID 的 param 模板嘗試 6 種排列；sganggs 只對非深夜遺物做排列，深夜遺物改用**按列配對**：以 759 件真實深夜遺物驗證「第 i 條正面詞條需詛咒 ⇔ 第 i 條負面詞條存在」，零違反。sganggs 也收錄了一件真實存檔反例 2013212：param 模板是 CCC、沒有詛咒槽，實際卻是 3 條 A 池詞條＋3 條負面詞條。所以**遺物 ID 對應的 param 模板不一定等於實際的詞條組成**【推論，外部實證】，檢查存檔時應以按列配對為準，不要用 ID 的模板判非法（詳見 [deep-relics.md §6](deep-relics.md)）。
- 若某詞條在 A/B/C 任一深夜池中可抽，但在該遺物實際分配到的那個池權重為 0，alfizari 會另列「嚴格非法」（strict invalid）作為警告。

### R7 唯一遺物

唯一遺物的每個槽只有一個固定詞條（清單見 [relic-list.md §2](relic-list.md)）。詞條與 param 不符即非法。同一唯一遺物重複持有通常可疑，但有官方確認的例外：1.03.2 以前可因 bug 重複取得 2070「安定者的遺志」，所以舊存檔中有重複的 2070 可能是正常遊玩的結果【確認】（[官方 1.03.2 patch notes](https://www.bandainamcoent.com/news/elden-ring-nightreign-patch-notes-version-1-03-2)；詳見 [unique-relics.md](unique-relics.md) U6）。

- 唯一遺物**不適用 R1**：192 種固定詞條中有 44 種在任何隨機池都抽不到。
- 唯一遺物**不保證符合 R4 的排列順序**：有 24 個唯一遺物在 param 中的詞條順序並不是依 (sortId, ID) 排列。比對時請比較詞條**集合**，不要比較順序。旁證：sganggs 對唯一遺物也套用 (sortId, ID) 順序檢查，但它的真實存檔交叉驗證只涵蓋詞條內容、沒有涵蓋順序，所以存檔中的實際順序仍是【推論】。
- 詳見 [unique-relics.md](unique-relics.md)。

---

## 5. 與外部檢查器的對照

### 5.1 my-missy.com

| 項目 | my-missy | 本整理 |
|---|---|---|
| 排序鍵 | `overrideEffectId` → `ID` 升序 | 同（`overrideEffectId` 就是 `effectSortId`，528 條共同詞條數值完全一致） |
| 互斥 | ID、`compatibilityId` 各自不可重複 | 同 |
| 可抽性 | 排除「Boss 專屬」「未實裝」；不分一般／深夜池 | 以抽取表權重 > 0 判斷，較精確。my-missy 的黑名單漏了 59 條抽不到的正面詞條（7 條「＋2 抗性」6003001–6003601、6633200、3 條只在唯一遺物上的詞條、26 條「○○的庇佑」、10 條「○○的不甘」、12 個 param 不存在的 ID），還多出 5 個 param 不存在的負面詞條 ID，並缺少深夜 B／C 池的 6623200【確認】 |
| 「附帶負面詞條」 | 標示需搭配負面詞條的詞條，可另選負面詞條；未選負面詞條不判非法 | 即 R6 的 A 池需詛咒詞條。my-missy 另把 7 條權重為 0 的「＋2 抗性」（6003001–6003601）標為需詛咒，與 param 不符 |
| 抽個遺物 | 將可抽詞條依 `compatibilityId` 分組 → 洗牌取 3 組 → 每組隨機 1 條 → 排序；需詛咒者再隨機配 1 條負面詞條 | 真實遊戲是逐槽**加權**抽取（§3）。my-missy 是等機率抽組，而且不分一般／深夜池、沒有排除抽不到的詞條，負面詞條也可能重複，所以**不保證合法**：以本專案的 `rules.check` 判定模擬 2 萬次，約 47–48% 合法【推論：本地模擬，演算法取自其 `B9rBiFCl.js`】 |
| 遺物種類／尺寸／顏色 | 固定 3 條，不分顏色 | 可依尺寸、深夜模板決定詞條數與池 |

注意：my-missy 把 `compatibilityId = null` 也當成會重複。由於一般池中沒有 -1 的詞條，對一般遺物沒有影響。自己實作時，`-1` 應視為不限制。

### 5.2 relic-checker.teamclerks.net

資料日期 2026-06-24（詞條清單含 14 條學者、送葬者的 DLC 詞條，但角色限定資料只涵蓋 8 位角色、固定遺物沒有學者／送葬者；出擊獎勵沒有 DLC 權重），規則取自其前端 bundle【確認】。

| 項目 | teamclerks | 本整理 |
|---|---|---|
| 排序 | 每條詞條一個 rollOrder，嚴格遞增 | 與 (sortId, ID) 順序完全一致（473 條，0 對不一致） |
| 互斥 | 自訂的 rollGroup（ATTACK、SKILL、SPELL、CHARACTER…），沒有用 `compatibilityId` | 比它嚴格 269 對：改武器戰技與改魔法／禱告同屬 compat 300（200 對），同能力不同等級也互斥（69 對）。它禁止而我們允許的組合是 0 對 |
| 可抽性 | 每條詞條標 STD／DoN／BTH，不分 1.02／1.03 池與 A／B／C 池 | 一般池 340 條完全相同。深夜池有 3 條相反：7006000／7006100 它標可上深夜，param 權重是 0；7110000 它標只限一般，param 在 B／C 池權重 55，所以原版帶 7110000 的深夜遺物會被它判成 *Likely cheated* |
| 詞條數 | 只檢查上限（≤ 尺寸） | 必須等於尺寸（R5）：param 沒有任何「空詞條且權重 > 0」的列 |
| 需詛咒 | requiresDebuff 49 條，依列配對 | 相同（49 條、24 條詛咒） |
| 固定遺物 | 45 件，其中 9 件少了詞條；名稱轉 ID 取第一個同名詞條；也套用排序檢查 | 以 `EquipParamAntique` 各槽的表為準，比較集合 |

結論：teamclerks 不能用來證明一件遺物合法（互斥太寬），也可能把合法的深夜遺物誤判為作弊（7110000）。

---

## 6. 注意事項與未確認事項

- **版本變動**：1.02 → 1.03 新增 50 條詞條（290 → 340）與商店表 110/210/310。之後的 patch 可能再改表或改權重，更新時重跑 `tools/build_data.py` 即可。
- **線上風險**：多個工具都警告，不要在線上使用改過的或非法的遺物。伺服器或反作弊的檢查不公開，規則可能隨 patch 改變。
- **顏色／尺寸機率**未取得（ItemLotParam 不在目前資料中）。
- **繁中名稱**取自遊戲內 zh_TW 文字檔，與台灣版遊戲一致。部分詞條名稱含全形空白或換行，已在建置時壓平成單行。

---

## 7. 來源

- 參考網站：[my-missy.com/nightreign-relics](https://my-missy.com/nightreign-relics)（黑夜君临合法遗物检测；規則取自頁面提示與其 JS `_nuxt/B9rBiFCl.js`，詞條資料 `/api/nightreign-effects`）
- 參考網站：[relic-checker.teamclerks.net](https://relic-checker.teamclerks.net/)（規則與資料取自前端 bundle `_app/immutable/nodes/2.CHh1KW8j.js`，2026-06-24）
- 版本：[官方 1.03.2 patch notes](https://www.bandainamcoent.com/news/elden-ring-nightreign-patch-notes-version-1-03-2)、[wiki.gg Patch Notes](https://eldenring.wiki.gg/wiki/Nightreign:Patch_Notes)、[Fextralife Patch Notes](https://eldenringnightreign.wiki.fextralife.com/Patch+Notes)（1.03.5 hotfix）
- Param 欄位說明：本機 `Reference/Smithbox/src/Smithbox.Data/Assets/PARAM/NR/`（Defs 與 Param Annotations）／[vawser/Smithbox](https://github.com/vawser/Smithbox)
- Param dump 與 en_US/zh_CN 文字：[BlueWhiteCloud/nightreign-relic-build-tool](https://github.com/BlueWhiteCloud/nightreign-relic-build-tool)（`relic_viewer/Resources/`）
- zh_TW 文字、遺物 ID 區段、合法性檢查實作：[alfizari/Elden-Ring-Nightreign-Save-Editor](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor)（`src/relic_checker.py`、`src/globals.py`）
- 規則說明與深夜遺物實證：[sganggs/nightreign-relic-checker](https://github.com/sganggs/nightreign-relic-checker)（README〈判定規則〉）
- 規則實作：[yk23311/Nightreign-Relic-Editor](https://github.com/yk23311/Nightreign-Relic-Editor)（`domain/rules.py`：Roll_Order 非遞減、Roll_Group 不重複、Req_Debuff）
- 規則實作：[Doublemoses/NightreignRelicValidator](https://github.com/Doublemoses/NightreignRelicValidator)（Category 不重複、依 Priority → ID 排序）
- 其他參考：[eldenring.wiki.gg Nightreign:Relics](https://eldenring.wiki.gg/wiki/Nightreign:Relics)、[Round Table Codex Reliquary](https://paraphrazetutorials.github.io/nightreign-data-tools/Reliquary/)、[BWIKI 遗物效果](https://wiki.biligame.com/nightreign/%E9%81%97%E7%89%A9%E6%95%88%E6%9E%9C)
