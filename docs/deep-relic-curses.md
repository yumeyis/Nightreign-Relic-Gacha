# 深夜遺物的負面詞條（詛咒）：完整規則與機制

> 整理日期：2026-12-04。資料版本：Regulation 1.03.4（≡ 1.03.5，遺物 param 相同）+ DLC「The Forsaken Hollows」。
> 標示說明：**【確認】** 來自遊戲參數表、Smithbox 欄位說明，或以真實存檔驗證過；**【推論】** 是依資料推導、尚未經實機證實。
> 一般規則見 [relic-rules.md](relic-rules.md)（本文件是其中 R6 的完整版）；表的格式見 [relic-tables.md](relic-tables.md)。

---

## 0. 重點摘要

1. 只有 **A 池**的正面詞條會帶負面詞條，**每條 A 池詞條恰好配 1 條**。B 池、C 池的詞條一律不帶。
2. 負面詞條只能是詛咒表 `3000000` 的 **24 條**之一，每條機率相同。同一件遺物上**不會重複**。
3. 負面詞條數 = 遺物模板中 A 槽的數量（0～3），由遊戲掉落時決定。
4. 負面詞條顯示在**它所屬正面詞條的同一列下方**；整件遺物依正面詞條的 `(sortId, ID)` 排序，負面詞條跟著所屬詞條移動。
5. 有 2 條以上 A 池詞條時，**哪條負面詞條配給哪條正面詞條是隨機的**。合法性上沒有任何配對限制，用權重也無法指定。

---

## 1. 相關的表與欄位

| 項目 | 值 | 說明 |
|---|---|---|
| 正面詞條表 A | `2000000` | 49 條可抽。**需詛咒**的詞條都在這裡 |
| 正面詞條表 B | `2100000` | 1.02 版深夜遺物用，277 條，不帶詛咒 |
| 正面詞條表 C | `2200000` | 1.03／DLC 版深夜遺物用，不帶詛咒。無 DLC 時 277 條，有 DLC 時 283 條 |
| 詛咒表 | `3000000` | 24 條，權重全部是 100，`chanceWeight_dlc` 全是 -1，有沒有 DLC 都一樣 |
| `EquipParamAntique.attachEffectTableId_1..3` | — | 第 1～3 槽的正面詞條表 |
| `EquipParamAntique.attachEffectTableId_curse1..3` | — | 第 1～3 槽的詛咒表；`-1` 表示該槽沒有詛咒 |
| `EquipParamAntique.isDeepRelic` | 1 | 只有深夜遺物會抽詛咒表；一般遺物即使填了也不會抽（Smithbox 說明）【確認】 |

**槽位對應【確認】**：在全部 216 個可取得的深夜遺物 row 中（另有 6 個 `isDeepRelic`=1 的停用測試 row，7900003–7900015，不計），「第 i 槽的正面詞條表是 A」⇔「第 i 槽的詛咒表是 `3000000`」，沒有例外。換句話說，詛咒槽 i 就是正面槽 i 的詛咒。

**「需詛咒」的定義**：只能從 A 表抽到、不在 B／C 表的詞條，共 49 條。
- A 與 B、C 完全沒有交集（A∩B = A∩C = ∅），A 池詞條也都不在一般遺物池。【確認】
- 49 條中有 22 條的 `compatibilityId` = 100（「提升○○攻擊力」系列），所以**一件深夜遺物最多只能有 1 條攻擊力類 A 池詞條**，且不能同時有一般攻擊力類的 B／C 池詞條。
- 完整清單見 [relic-list.md §3.2](relic-list.md)。

---

## 2. 模板：決定有幾條負面詞條

深夜遺物共有 18 種 row 組合（1.02 版 9 種、1.03 版 9 種）。每種 4 色 × 3 個圖示，各 12 個 row。【確認】

| 模板 | 版本 | 遺物 ID 範圍 | 正面詞條表（第 1→3 槽） | 負面詞條數 |
|---|---|---|---|---|
| A | 1.02 | 2000000–2000320 | A | 1 |
| AB | 1.02 | 2000001–2000321 | A, B | 1 |
| ABB | 1.02 | 2000002–2000322 | A, B, B | 1 |
| AA | 1.02 | 2001001–2001321 | A, A | 2 |
| AAB | 1.02 | 2001002–2001322 | A, A, B | 2 |
| AAA | 1.02 | 2002002–2002322 | A, A, A | 3 |
| B／BB／BBB | 1.02 | 2003000–2003322 | B… | 0 |
| A | 1.03 | 2010000–2010320 | A | 1 |
| AC | 1.03 | 2010001–2010321 | A, C | 1 |
| ACC | 1.03 | 2010002–2010322 | A, C, C | 1 |
| AA | 1.03 | 2011001–2011321 | A, A | 2 |
| AAC | 1.03 | 2011002–2011322 | A, A, C | 2 |
| AAA | 1.03 | 2012002–2012322 | A, A, A | 3 |
| C／CC／CCC | 1.03 | 2013000–2013322 | C… | 0 |

- 在 param 裡，**A 槽一定排在前面**。
- 掉落哪種模板、顏色和尺寸，由掉落表（ItemLotParam／ItemTableParam）決定，不在上述參數中。修改詞條表**無法**控制模板。
- 【推論】深夜模式的出擊掉落是哪一版目前未知，很可能是 1.03 版（A＋C）：Regulation 1.03.1 把出擊獎勵（推測為 ItemTableParam `47200`–`47403`）原本指向全部 108 個 1.02 版遺物的 `itemId` 改掉了，新值不在本機資料中。1.03 版也可透過 DLC 版的「深夜情景原石」取得。詳見 [deep-relics.md §5](deep-relics.md)。

---

## 3. 生成流程

依 Smithbox 欄位說明（`ATTACHEFFECT_TABLE_PARAM_ST`、`EQUIP_PARAM_ANTIQUE_ST`）：

```
已抽 = {}                                  # 同時記錄詞條 ID 與 compatibilityId
for i in 1..3:                              # 正面詞條
    if attachEffectTableId_i != -1:
        正面[i] = 加權抽取(表_i, 排除 已抽 中的 ID 與 compatibilityId)
for i in 1..3:                              # 負面詞條（只有 isDeepRelic 時）
    if attachEffectTableId_curse_i != -1:
        負面[i] = 加權抽取(3000000, 排除 已抽 中的 ID 與 compatibilityId)
把 (正面[i], 負面[i]) 視為一列，依 正面 的 (sortId, ID) 排序後顯示
```

- **【確認】** 每次抽取都會排除「已在這件遺物上的詞條 ID 與 compatibilityId」。Smithbox 的說明是「excludes the effects and curses already rolled」。
- 正面、負面詞條共用同一個排除集合；24 條詛咒的 compatibilityId 各不相同，也不和任何正面詞條相同。所以實際效果就是**負面詞條不會重複**。
- **【確認】** 24 條詛咒權重相同（100）。一般情況下第一條負面詞條是 24 選 1；第二條是剩下 23 條選 1，依此類推。
- **【推論】** 正面詞條是否全部抽完才抽負面詞條，Smithbox 的說明沒有明寫。不過兩者的 compatibilityId 沒有交集，先後順序不影響結果。

---

## 4. 配對規則（哪條負面詞條屬於哪條正面詞條）

### 4.1 規則

- **【確認】** 負面詞條與它所屬的正面詞條在同一列，是**以列為單位配對**。sganggs 檢查了 759 件真實深夜遺物，全部符合「第 i 條正面詞條是需詛咒詞條 ⇔ 第 i 條負面詞條存在」，沒有例外。
- **【確認】** 排序（R4）只看正面詞條的 `(sortId, ID)`。負面詞條跟著它的正面詞條移動，本身的 sortId 不影響排列。
- **【確認】** 不需詛咒的正面詞條（B／C 池）那一列的負面詞條**必須是空的**。
- **【確認】** 配對沒有內容上的限制：任何一條詛咒都可以配任何一條 A 池詞條。合法性檢查器（alfizari、sganggs、my-missy）都沒有配對限制，參數中也沒有相關欄位。

### 4.2 為什麼配對是隨機的

- 生成時，詛咒槽 i 綁在正面槽 i 上。但模板中的 A 槽全部都從同一張表 `2000000` 抽，所以「哪條 A 池詞條落在第幾槽」本身就是隨機的。
- 詛咒也都從同一張 `3000000` 抽，因此有 2 條以上 A 池詞條時，負面詞條與正面詞條的配對是隨機的。
- 以 AA 模板、指定 2 條 A 池詞條與 2 條負面詞條為例，兩種配對各約 50%。
- 修改權重只能決定**會出現哪些**詞條，**無法**決定配對。要固定配對，只能讓每個 A 槽各自指向不同的單一詞條表，也就是修改 `EquipParamAntique` 的表 ID（Night-vassal 的做法）。regtool 目前沒有這樣做。

### 4.3 存檔中的表示方式

- 存檔中每件遺物有 6 個詞條欄位：`[正面1, 正面2, 正面3, 負面1, 負面2, 負面3]`。**負面 i 對應正面 i**。
- 空欄位的值是 `-1`／`0`／`4294967295`（0xFFFFFFFF）。
- 正面詞條依 `(sortId, ID)` 排好，負面詞條隨所屬詞條一起移動。所以存檔裡負面詞條的順序，就是它所屬正面詞條的順序。
- 來源：alfizari 存檔編輯器的 `relic_checker.py` 與 sganggs 的存檔檢查器。

---

## 5. 合法性檢查清單

一件深夜遺物要合法，負面詞條必須同時滿足：

| # | 規則 | 違反時（alfizari 的錯誤代碼） |
|---|---|---|
| C1 | 有詛咒表的槽（A 槽），該列的負面詞條**不可為空** | `CURSE_REQUIRED_BY_EFFECT` |
| C2 | 沒有詛咒表的槽（B／C 槽、空槽），該列的負面詞條**必須為空** | `CURSE_MUST_EMPTY` |
| C3 | 負面詞條必須是 `3000000` 中權重 > 0 的 24 條之一 | `CURSE_NOT_IN_ROLLABLE_POOL` |
| C4 | 負面詞條之間 ID／compatibilityId 不可重複，也不可和正面詞條衝突 | `CURSE_CONFLICT` |
| C5 | 需詛咒的正面詞條數 ≤ 負面詞條數。搭配 C1、C2，就是兩者必須相等 | `CURSES_NOT_ENOUGH` |
| C6 | 列配對：第 i 列正面詞條是需詛咒詞條 ⇔ 第 i 列負面詞條存在 | （sganggs 的規則） |
| C7 | 整體符合某個真實模板。因為排序會打亂槽位，檢查時嘗試 6 種排列，只要有一種吻合模板即可（alfizari）。【推論】遺物 ID 的 param 模板不一定等於實際組成（真實存檔反例 2013212，見 [deep-relics.md §6](deep-relics.md)），sganggs 對深夜遺物只用 C6 的按列配對 | `EFFS_NOT_SORTED` 等 |

補充：
- alfizari 另有「嚴格非法」的檢查（warning 等級）。某詞條在 A／B／C 任一池可抽，但在該遺物實際分配的池中權重為 0 時會被標出，例如 C 池的 DLC 專屬詞條出現在 1.02 版深夜遺物上。
- 選擇器（`nrrelic/rules.py`）在**選擇階段**只檢查 C3、C4 與「負面詞條數 ≤ 3 − 已選 B／C 池詞條數」（R6，見 §8）。負面詞條可以留空，因為遊戲會自動補抽；配對則由遊戲決定。

---

## 6. 24 條負面詞條

每條的 `compatibilityId` 都等於自己的 ID，彼此不衝突；權重都是 100。

| ID | 繁體中文 | English |
|---:|---|---|
| 6820000 | 受到損傷時，會累積中毒量表 | Taking Damage Causes Poison Buildup |
| 6820100 | 受到損傷時，會累積猩紅腐敗量表 | Taking Damage Causes Rot Buildup |
| 6820200 | 受到損傷時，會累積凍傷量表 | Taking Damage Causes Frost Buildup |
| 6820300 | 受到損傷時，會累積出血量表 | Taking Damage Causes Blood Loss Buildup |
| 6820400 | 受到損傷時，會累積發狂量表 | Taking Damage Causes Madness Buildup |
| 6820500 | 受到損傷時，會累積催眠量表 | Taking Damage Causes Sleep Buildup |
| 6820600 | 受到損傷時，會累積死亡量表 | Taking Damage Causes Death Buildup |
| 6830000 | 降低力氣、智力 | Reduced Strength and Intelligence |
| 6830100 | 降低靈巧、信仰 | Reduced Dexterity and Faith |
| 6830200 | 降低智力、靈巧 | Reduced Intelligence and Dexterity |
| 6830300 | 降低信仰、力氣 | Reduced Faith and Strength |
| 6830400 | 降低生命力、感應 | Reduced Vigor and Arcane |
| 6840000 | 減少獲得的盧恩 | Reduced Rune Acquisition |
| 6840100 | 降低聖杯瓶恢復量 | Reduced Flask HP Restoration |
| 6840200 | 降低絕活量表累積 | Ultimate Art Charging Impaired |
| 6850200 | 降低對所有異常狀態的抵抗力 | All Resistances Down |
| 6850500 | 持續減少ＨＰ | Continuous HP Loss |
| 6850700 | 閃避後的當下，降低減傷率 | Reduced Damage Negation After Evading |
| 6850800 | 連續閃避時，降低減傷率 | Repeated Evasions Lower Damage Negation |
| 6850900 | 使用聖杯瓶時，降低減傷率 | Reduced Damage Negation for Flask Usages |
| 6851200 | ＨＰ沒有全滿時，降低攻擊力 | Lower Attack When Below Max HP |
| 6851300 | ＨＰ沒有全滿時，累積中毒量表 | Poison Buildup When Below Max HP |
| 6851400 | ＨＰ沒有全滿時，累積猩紅腐敗量表 | Rot Buildup When Below Max HP |
| 6851700 | 瀕死時，降低ＨＰ上限 | Near Death Reduces Max HP |

---

## 7. 原版機率

以下假設沒有其他詞條衝突：

| 情況 | 機率 |
|---|---|
| 1 個 A 槽的遺物出現某一條指定的負面詞條 | 1/24 ≈ 4.2% |
| 2 個 A 槽的遺物包含某一條指定的負面詞條 | 1 − (23/24 × 22/23) = 2/24 ≈ 8.3% |
| 2 個 A 槽的遺物剛好是指定的 2 條負面詞條（不論配對） | 2/24 × 1/23 ≈ 0.36% |
| 同上，而且配對也正確 | ≈ 0.18% |

---

## 8. 選擇器／regtool 的做法

在選擇器勾選「深夜遺物」，或使用 `regtool force --scope deep`：

1. 選擇器中「詞條 i」選了 A 池詞條時，會出現一個負面詞條欄位，可指定或留空。已選任一詞條後，**空的「詞條 i」也可以只指定負面詞條**：代表這一列由遊戲隨機抽一條 A 池詞條，再配上指定的負面詞條。
2. 寫入詛咒表 `3000000`：
   - 指定的負面詞條權重設為 100。
   - 另外補「3 − 已指定數」條權重 1 的填充詛咒：原版權重最高、彼此 compatibilityId 不同、且不與所選詞條衝突（24 條詛咒各自一個互斥組，也不和任何正面詞條同組【確認】）。
   - 其餘設為 0。
   - 這樣 AAA 模板仍能抽滿 3 條，不會出現空的負面詞條欄位（違反 C1）。
   - 沒有指定任何負面詞條時，詛咒表維持原版，由遊戲隨機抽。
3. 指定的負面詞條**會出現**在遺物上，前提是模板有足夠的 A 槽，每次抽取約 98%。但它**不一定**配在選擇器同一列的 A 池詞條上（見 §4.2）：
   - 1 條 A 池詞條：配對確定。
   - 2 條：各約 50%。
   - 3 條：6 種排列各約 1/6。
4. 負面詞條數的上限是「3 − 已選 B／C 池詞條數」（R6）：原版每個 A 槽各帶 1 條負面詞條，B／C 槽不帶，所以負面詞條可以比已選的 A 池詞條多，多出的會配在遊戲隨機抽到的 A 池詞條上，只有 A 槽數夠多的模板會帶齊（例：選 1 條 C 池詞條＋1 條負面詞條，AC、ACC、AAC、AA… 這類模板會帶；C、CC、CCC 不帶）。超過上限（例：1 條 B／C 池詞條＋3 條負面詞條）原版不可能出現，判為不合法。【推論，外部實證】（依據 sganggs 以 759 件真實深夜遺物驗證的「依列配對」，零違反；param 的 `EquipParamAntique` 模板不一定等於實際詞條組成，見 [deep-relics.md §3](deep-relics.md)）
5. 模擬結果會列出每種模板的「正面詞條＋負面詞條」組合與機率。顯示的負面詞條是整件遺物有哪些，不代表配對。

---

## 9. 尚未證實的部分

- 正面與負面詞條的實際抽取先後，以及配對是否完全依槽位綁定。目前只確認「列配對存在」，以及配對沒有內容限制。
- 詛咒表若沒有可抽的項目，遊戲會怎麼處理（推測是留空，產生非法遺物）。
- 深夜模式的出擊掉落是否完全不會出現 C 池（1.03 版）深夜遺物。

---

## 10. 來源

- 本機 Smithbox：`Reference/Smithbox/src/Smithbox.Data/Assets/PARAM/NR/Param Annotations/English/`（`EQUIP_PARAM_ANTIQUE_ST.json` 的 `attachEffectTableId_curse1..3`、`isDeepRelic`；`ATTACHEFFECT_TABLE_PARAM_ST.json`）
- 參數資料：`data/raw/Param/EquipParamAntique.csv`、`AttachEffectTableParam.csv`（Regulation 1.03.4 ≡ 1.03.5 + DLC）
- [alfizari/Elden-Ring-Nightreign-Save-Editor](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor)：`src/relic_checker.py`（`InvalidReason`、`effect_needs_curse`、`sort_effects`、`is_strict_invalid`）
- [sganggs/nightreign-relic-checker](https://github.com/sganggs/nightreign-relic-checker)：README〈存檔檢查的校驗項〉（759 件深夜遺物零違反的列配對規則）
- [yk23311/Nightreign-Relic-Editor](https://github.com/yk23311/Nightreign-Relic-Editor)：`domain/rules.py`（Req_Debuff 規則）
- [dremary/Night-vassal](https://github.com/dremary/Night-vassal)：以修改 `EquipParamAntique` 表 ID 固定深夜遺物詞條的做法
