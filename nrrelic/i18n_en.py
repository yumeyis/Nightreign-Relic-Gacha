# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""English translations. Key = the Traditional Chinese source string used in `i18n.t(...)` (and in ui/app.js,
ui/index.html); value = English with the same `{placeholders}`. tests/test_i18n.py checks that every source
string has an entry and that placeholders match."""

EN: dict[str, str] = {
    # ---- separators (joined lists)
    "、": ", ",
    "；": "; ",
    "　＋　": "  +  ",

    # ---- rules.py (legality check)
    "資料": "Data",
    "種類": "Kind",
    "範圍": "Scope",
    "依據": "Basis",
    "提醒": "Note",
    "R1 可抽": "R1 Rollable",
    "R2 ID 不重複": "R2 Unique IDs",
    "R3 互斥組不重複": "R3 No exclusive-group clash",
    "R5 詞條數": "R5 Effect count",
    "R6 負面詞條": "R6 Curses",
    "未知詞條 ID: {ids}": "Unknown effect ID: {ids}",
    "載入的 regulation.bin 的遺物表有 {n} 個內建資料沒有的詞條（例: {ex}）；遊戲版本可能比本工具新，請更新本工具":
        "The loaded regulation.bin's relic tables contain {n} effects missing from the bundled data (e.g. {ex}); "
        "the game may be newer than this tool, please update the tool",
    "已選 {n} 條正面詞條（需要 1~3 條）": "{n} positive effect(s) chosen (1-3 required)",
    "沒有重複": "No duplicates",
    "重複: {names}": "Duplicate: {names}",
    "{a} ↔ {b}（互斥組 {c}）": "{a} ↔ {b} (exclusive group {c})",
    "沒有互斥衝突": "No exclusivity conflicts",
    "負面詞條不能放在正面欄位，反之亦然: {names}": "A curse cannot go in a positive slot, nor the reverse: {names}",
    "一般遺物不會有負面詞條": "Normal relics never carry curses",
    "全部在一般遺物詞條池": "All are in the normal relic effect pool",
    "不在一般遺物詞條池（Boss 專屬／深夜專屬／未實裝）: {names}":
        "Not in the normal relic effect pool (boss-only / Nightfarer-only / unreleased): {names}",
    "全部在深夜遺物詞條池": "All are in the deep relic effect pool",
    "不在深夜遺物詞條池: {names}": "Not in the deep relic effect pool: {names}",
    "可套用": "Applicable",
    "不可抽: {names}": "Cannot roll: {names}",
    "需詛咒的 A 池詞條 {need} 條、已指定負面詞條 {cur} 條":
        "{need} pool-A effect(s) need a curse, {cur} curse(s) specified",
    "（負面詞條只會配在 A 池詞條上；已選 {non_a} 條 B/C 池詞條，最多只剩 {left} 個 A 槽）":
        " (curses only attach to pool-A effects; {non_a} pool-B/C effect(s) chosen, at most {left} A slot(s) left)",
    "（未指定的負面詞條由遊戲隨機抽）": " (unspecified curses are rolled randomly by the game)",
    "（多出的負面詞條會配在隨機 A 池詞條上；只有 A 槽數 ≥ {n} 的模板會帶齊，命中率較低）":
        " (extra curses attach to random pool-A effects; only templates with at least {n} A slots carry them all, "
        "so the hit rate is lower)",
    "有 2 個以上 A 槽帶負面詞條時，負面詞條和哪條 A 詞條配成一列無法指定":
        "When 2 or more A slots carry curses, which curse pairs with which A effect cannot be chosen",
    "DLC 詞條（{names}）只有擁有 DLC 時抽得到；若遊戲以未擁有 DLC 抽取，{then}":
        "DLC effects ({names}) only roll with the DLC; if the game rolls without the DLC, {then}",
    "C 池只會抽到其他所選詞條或少數固定的常見填充詞條":
        "pool C only rolls your other chosen effects or a few fixed common filler effects",
    "這些槽維持原版隨機": "those slots stay vanilla-random",
    "1.03／DLC 新詞條（{names}）：出擊獎勵只有擁有 DLC 時抽得到（未擁有時這些槽維持原版隨機），1.02 舊池商店抽不到":
        "New 1.03/DLC effects ({names}): expedition rewards only roll them with the DLC (without it those slots stay "
        "vanilla-random); the 1.02 shop pool cannot roll them",
    "沒有任何遺物來源可以抽到這個組合": "No relic source can roll this combination",
    "已勾選的套用範圍都抽不到這個組合，請改勾其他範圍":
        "None of the ticked scopes can roll this combination; tick other scopes",

    # ---- tables.py / rules.py labels
    "細膩 Delicate": "Delicate",
    "端正 Polished": "Polished",
    "遼闊 Grand": "Grand",
    "商店「情景原石」1.02 舊池（遺物 ID 100-199）": "Shop \"Scenic Flatstone\" 1.02 old pool (relic IDs 100-199)",
    "商店「情景原石」1.03 現行池（遺物 ID 200-299）": "Shop \"Scenic Flatstone\" 1.03 current pool (relic IDs 200-299)",
    "深夜遺物 1.02（遺物 ID 2000000-2003xxx，A + B）": "Deep relics 1.02 (relic IDs 2000000-2003xxx, A + B)",
    "深夜遺物 1.03/DLC（遺物 ID 2010000-2013xxx，A + C）": "Deep relics 1.03/DLC (relic IDs 2010000-2013xxx, A + C)",
    "商店情景原石 1.03 現行池": "Shop Scenic Flatstone, 1.03 current pool",
    "商店情景原石 1.02 舊池": "Shop Scenic Flatstone, 1.02 old pool",
    "出擊獎勵（10 組）": "Expedition rewards (10 groups)",
    "深夜遺物 1.02（A + B）": "Deep relics 1.02 (A + B)",
    "深夜遺物 1.03／DLC（A + C）": "Deep relics 1.03/DLC (A + C)",
    **{f"出擊獎勵 第 {k} 組（遺物 ID 100{k}xxx）": f"Expedition rewards group {k} (relic IDs 100{k}xxx)" for k in range(10)},

    # ---- planner.py
    "有 DLC": "with DLC",
    "無 DLC": "without DLC",
    "含 DLC": "with DLC",
    "不含 DLC": "without DLC",
    "需要 1~3 個正面詞條": "1-3 positive effects are required",
    "負面詞條最多 3 個": "At most 3 curses",
    "未知詞條 ID {i}（data/effects.json 沒有；遊戲更新後請重建資料）":
        "Unknown effect ID {i} (not in data/effects.json; rebuild the data after a game update)",
    "{name} 是負面詞條，請放在 --curses": "{name} is a curse; put it in --curses",
    "{name} 不是負面詞條": "{name} is not a curse",
    "詞條 ID 重複（規則 R2）": "Duplicate effect ID (rule R2)",
    "{a} 與 {b} 的 compatibilityId 同為 {c}（規則 R3 互斥）": "{a} and {b} share compatibilityId {c} (rule R3, mutually exclusive)",
    "表 {table} 只剩 {n} 個可抽詞條（{dlc}），輸入檔看起來已被修改過；請改用原版 regulation.bin 作為基準檔。":
        "Table {table} has only {n} rollable effect(s) ({dlc}); the input file looks modified. "
        "Use the vanilla regulation.bin as the baseline.",
    "內部檢查失敗：{fam} {shape} 表 {table} 會抽到原版（{dlc}）抽不到的詞條 {ids}":
        "Internal check failed: {fam} {shape} table {table} could roll effects vanilla cannot roll ({dlc}): {ids}",
    "內部檢查失敗：{fam} {shape} 第 {slot} 槽（表 {table}，{dlc}）可能被前面的詞條擋住而留下空槽":
        "Internal check failed: {fam} {shape} slot {slot} (table {table}, {dlc}) could be blocked by earlier "
        "effects and left empty",
    "權重需滿足 1 ≤ 填充權重 < 選中權重 ≤ {max}": "Weights must satisfy 1 ≤ filler weight < chosen weight ≤ {max}",
    "一般遺物沒有負面詞條（規則 R6）；指定負面詞條時請選擇深夜遺物範圍":
        "Normal relics have no curses (rule R6); choose a deep relic scope when specifying curses",
    "載入的 regulation.bin 的遺物表有 {n} 個內建資料沒有的詞條（例: {ex}）；遊戲版本可能比本工具新，請更新本工具後再寫入。":
        "The loaded regulation.bin's relic tables contain {n} effects missing from the bundled data (e.g. {ex}); "
        "the game may be newer than this tool. Update the tool before writing.",
    "表 {table}: 只找到 {found} 個填充詞條（需要 {need}），部分模板可能出現空槽，已取消":
        "Table {table}: only {found} filler effect(s) found ({need} needed); some templates could end up with an "
        "empty slot, cancelled",
    "{fam}: 一般遺物沒有負面詞條，--curses 對此範圍無效": "{fam}: normal relics have no curses, --curses has no effect here",
    "略過 {fam}: 1.03 現行池的情景原石只在 DLC 版商店販售（推論）":
        "Skipped {fam}: the 1.03 Scenic Flatstones are only sold in the DLC shop (inferred)",
    "略過 {fam}: {names} 在此池不可抽（{dlc}）": "Skipped {fam}: {names} cannot roll in this pool ({dlc})",
    "略過 {fam}: {names} 不在 A/{letter} 池": "Skipped {fam}: {names} not in pool A/{letter}",
    "略過 {fam}: 有負面詞條不在詛咒池": "Skipped {fam}: a curse is not in the curse pool",
    "負面詞條（{n} 條）只會配在 A 池詞條上；已選 {non_a} 條 {letter} 池詞條，最多只剩 {left} 個 A 槽（規則 R6）":
        "Curses ({n}) only attach to pool-A effects; {non_a} pool-{letter} effect(s) chosen, at most {left} A slot(s) "
        "left (rule R6)",
    "{fam}: 指定的負面詞條比所選 A 池詞條多，多出的會配在隨機 A 池詞條上；只有 A 槽數 ≥ {n} 的模板會帶齊所有指定的負面詞條":
        "{fam}: more curses were specified than chosen pool-A effects; the extra ones attach to random pool-A "
        "effects, and only templates with at least {n} A slots carry all specified curses",
    "沒有任何範圍可以套用（詳見警告）:": "No scope can be applied (see warnings):",
    "這張表只會抽到其他所選詞條或少數固定的常見填充詞條": "this table only rolls your other chosen effects or a few fixed common filler effects",
    "{label} 只有擁有 DLC 才抽得到（{keys}）；若遊戲以未擁有 DLC 抽取，{then}，不會產生非法遺物":
        "{label} only rolls with the DLC ({keys}); if the game rolls without the DLC, {then}, so no illegal relic is produced",
    "合法顯示順序: ": "Legal display order: ",

    # ---- live.py
    "即時修改需要在 Windows（與遊戲同一台電腦）上執行": "Live editing must run on Windows, on the same PC as the game",
    "OpenProcess 失敗（錯誤碼 {code}）：請確認遊戲以關閉 EAC 的方式啟動（例如 me3），必要時以系統管理員身分執行本程式":
        "OpenProcess failed (error {code}): make sure the game was started with EAC disabled (e.g. via me3); "
        "run this program as administrator if needed",
    "CreateToolhelp32Snapshot 失敗（錯誤碼 {code}）": "CreateToolhelp32Snapshot failed (error {code})",
    "找不到執行中的 {exe}：請先啟動遊戲（關閉 EAC）": "{exe} is not running: start the game first (with EAC disabled)",
    "找不到 {exe} 主模組（可能需要以系統管理員身分執行）": "Main module of {exe} not found (you may need to run as administrator)",
    "ReadProcessMemory 0x{addr:X} 失敗（錯誤碼 {code}）": "ReadProcessMemory 0x{addr:X} failed (error {code})",
    "WriteProcessMemory 0x{addr:X} 失敗（錯誤碼 {code}）": "WriteProcessMemory 0x{addr:X} failed (error {code})",
    "找不到 param 特徵碼（AOB）：遊戲版本可能不相容，請以新版 Smithbox 的 Param Reloader 偏移檔（--offsets）重試":
        "Param signature (AOB) not found: the game version may be incompatible; retry with a newer Smithbox "
        "Param Reloader offsets file (--offsets)",
    "param 指標為 0：請等遊戲進入標題畫面／圓桌廳堂後再試":
        "The param pointer is 0: wait until the game reaches the title screen / Roundtable Hold, then retry",
    "遊戲記憶體中的列數 {count} ≠ 基準檔 {base}：基準 regulation.bin 與遊戲版本不符":
        "Row count in game memory {count} ≠ baseline {base}: the baseline regulation.bin does not match the game version",
    "第 {i} 列 ID {rid} ≠ 基準檔 {exp}：不寫入任何資料": "Row {i} ID {rid} ≠ baseline {exp}: nothing was written",
    "第 {i} 列 attachEffectId {eid} ≠ 基準檔：不寫入任何資料": "Row {i} attachEffectId {eid} ≠ baseline: nothing was written",
    "權重超出範圍: {w}, {wd}": "Weight out of range: {w}, {wd}",

    # ---- eac.py
    "EAC 偵測：{state}": "EAC detection: {state}",
    "偵測到 EAC": "EAC detected",
    "未偵測到 EAC": "EAC not detected",
    "無法判斷（非 Windows）": "cannot tell (not Windows)",
    "  服務 {name}：{state}": "  Service {name}: {state}",
    "  EAC 程序：{names}": "  EAC processes: {names}",
    "無": "none",
    "  遊戲：{game}": "  Game: {game}",
    "未執行": "not running",
    "，由 {parent} 啟動": ", started by {parent}",
    "  mod 載入器：{name}": "  Mod loader: {name}",
    "EAC 服務 {name} 正在執行（{state}）": "EAC service {name} is running ({state})",
    "無法確認 EAC 服務 {name} 狀態（{state}）": "Cannot determine the state of EAC service {name} ({state})",
    "偵測到 EAC 程序：{names}": "EAC process detected: {names}",
    "{exe} 是由 EAC 啟動器 {boot} 啟動的": "{exe} was started by the EAC launcher {boot}",
    "EAC 偵測只在 Windows 上執行": "EAC detection only runs on Windows",

    # ---- backup.py
    "找不到遊戲的 regulation.bin，無法備份": "The game's regulation.bin was not found; cannot back up",
    "找不到遊戲存檔（%APPDATA%\\Nightreign），無法備份；請確認遊戲至少執行過一次":
        "The game save (%APPDATA%\\Nightreign) was not found; cannot back up. Make sure the game has been run at least once",
    "備份不完整：": "Backup incomplete: ",
    "（已保留部分備份於 {dest}）": " (the partial backup was kept at {dest})",

    # ---- service.py / ui_server.py
    "請先設定原版 regulation.bin 的路徑": "Set the path of the vanilla regulation.bin first",
    "找不到檔案: {path}": "File not found: {path}",
    "無法讀取 regulation.bin: {e}": "Cannot read regulation.bin: {e}",
    "已載入 regulation（BND4 版本 {ver}、{comp}、AttachEffectTableParam {rows} 列）":
        "Regulation loaded (BND4 version {ver}, {comp}, AttachEffectTableParam {rows} rows)",
    " ⚠ 表 110 可抽詞條過少，這個檔案可能已被修改過，請改用原版":
        " ⚠ Table 110 has too few rollable effects; this file may have been modified, use the vanilla one",
    "內建資料（Regulation 1.03.4 + DLC，遺物資料與 1.03.5 相同）；載入 regulation.bin 後改以你的遊戲版本判斷":
        "Bundled data (Regulation 1.03.4 + DLC; relic data is identical in 1.03.5); load regulation.bin to judge by your game version",
    "你載入的 regulation.bin": "Your loaded regulation.bin",
    "請至少勾選一個套用範圍": "Tick at least one scope",
    "其餘獎勵組採相同作法，結果相同": "The other reward groups are patched the same way, with identical results",
    "請輸入輸出路徑": "Enter an output path",
    "（已備份原檔為 {name}；之後請把基準檔改設為這個備份）": " (original backed up as {name}; set the baseline to this backup from now on)",
    "匯出失敗: {e}": "Export failed: {e}",
    "{pre}已寫入 {dst}，變更 {n} 列{msg}": "{pre}Wrote {dst}, {n} row(s) changed{msg}",
    "寫入前自動備份失敗，已取消寫入：{e}\n（可在「備份」區取消勾選「寫入前自動備份」以略過）":
        "Automatic backup before writing failed, write cancelled: {e}\n"
        "(untick \"Back up automatically before writing\" in the Backup section to skip it)",
    "已自動備份 {n} 個檔案到 Backup\\{name}。": "Automatically backed up {n} file(s) to Backup\\{name}. ",
    "偵測到: {path}": "Detected: {path}",
    "找不到 Steam 上的 Nightreign 安裝位置，請手動填入": "Nightreign was not found in your Steam libraries; enter the path manually",
    "未知的即時操作: {action}": "Unknown live action: {action}",
    "偵測到 Easy Anti-Cheat 正在執行，已取消操作（沒有碰觸遊戲程序）。\n請關閉遊戲，改用 me3 等不開 EAC 的方式啟動後再試；若同時開著其他使用 EAC 的遊戲，也請先關閉。":
        "Easy Anti-Cheat is running; the operation was cancelled (the game process was not touched).\n"
        "Close the game, start it without EAC (e.g. via me3) and try again; also close any other game that uses EAC.",
    "已連上遊戲（PID {pid}），遺物表與原版不同的列數: {diff}": "Connected to the game (PID {pid}); rows of the relic tables that differ from vanilla: {diff}",
    "已還原遊戲記憶體中的遺物表（{n} 列）": "Restored the relic tables in game memory ({n} rows)",
    "{pre}已寫入遊戲記憶體 {n} 列（範圍: {scopes}）。重開遊戲即恢復原狀。":
        "{pre}Wrote {n} row(s) into game memory (scopes: {scopes}). Restarting the game restores everything.",
    "請求內容必須是 JSON 物件": "The request body must be a JSON object",
    "已備份 {n} 個檔案（{mb:.1f} MB）到 {dir}": "Backed up {n} file(s) ({mb:.1f} MB) to {dir}",
    "；部分檔案失敗: ": "; some files failed: ",
    "無法啟動本機伺服器（127.0.0.1:{port} 可能已被佔用）：{e}": "Cannot start the local server (127.0.0.1:{port} may be in use): {e}",
    "請關閉重複開啟的視窗，或加上 --port 改用其他埠號。": "Close the duplicate window, or add --port to use another port.",
    "遺物詞條抽選已啟動: {url}  （關閉此視窗即結束）": "Relic effect selector started: {url}  (close this window to quit)",

    # ---- qt_app.py
    "NIGHTREIGN RELIC GACHA 黑夜君臨 遺物詞條抽選 v{version}": "NIGHTREIGN RELIC GACHA – Relic Effect Selector v{version}",
    "黑夜君臨 遺物詞條抽選": "Relic Effect Selector",
    "就緒": "Ready",
    "處理中…": "Working…",
    "免責聲明": "Disclaimer",
    "詞條選擇": "Effect selection",
    "一般遺物": "Normal relics",
    "深夜遺物": "Deep relics",
    "已擁有 DLC": "I own the DLC",
    "全部角色": "All Nightfarers",
    "通用詞條": "Common effects",
    "【{hero}】專屬": "{hero} only",
    # effect categories (nrrelic/categories.py) — wording follows the game's English relic filter
    "分類": "Category",
    "角色": "Nightfarer",
    "全部分類": "All categories",
    "一般": "General",
    "能力值": "Attributes",
    "攻擊力": "Attack Power",
    "技藝／絕活": "Character Skills / Ultimate Arts",
    "魔法": "Sorceries",
    "禱告": "Incantations",
    "減傷率": "Damage Negation",
    "對異常狀態的抵抗力": "Status Ailment Resistances",
    "恢復": "Restoration",
    "行動": "Actions",
    "出擊時的武器（戰技）": "Starting Armaments (Skill)",
    "出擊時的武器（附加）": "Starting Armaments (Imbue)",
    "出擊時的武器（魔法／禱告）": "Starting Armaments (Spell)",
    "出擊時的道具": "Starting Item",
    "出擊時的道具（結晶露滴）": "Starting Item (Tear)",
    "場地環境": "Environment",
    "隊伍成員": "Team Members",
    "僅限特定角色／武器": "Character / armament-specific",
    "僅限特定角色": "Character-specific",
    "僅限特定武器": "Armament-specific",
    "武器類別": "Armament type",
    "短劍": "Dagger",
    "直劍": "Straight Sword",
    "大劍": "Greatsword",
    "特大劍": "Colossal Sword",
    "刺劍": "Thrusting Sword",
    "重刺劍": "Heavy Thrusting Sword",
    "曲劍": "Curved Sword",
    "大曲劍": "Curved Greatsword",
    "刀": "Katana",
    "雙頭劍": "Twinblade",
    "斧": "Axe",
    "大斧": "Greataxe",
    "槌": "Hammer",
    "連枷": "Flail",
    "大槌": "Great Hammer",
    "特大武器": "Colossal Weapon",
    "矛": "Spear",
    "大矛": "Great Spear",
    "戟": "Halberd",
    "鐮刀": "Reaper",
    "軟鞭": "Whip",
    "拳頭": "Fist",
    "鉤爪": "Claw",
    "弓": "Bow",
    "大弓": "Greatbow",
    "弩": "Crossbow",
    "弩砲": "Ballista",
    "小盾": "Small Shield",
    "中盾": "Medium Shield",
    "大盾": "Greatshield",
    "手杖": "Glintstone Staff",
    "聖印記": "Sacred Seal",
    "減益": "Demerits",
    "減益（能力值）": "Demerits (Attributes)",
    "減益（減傷率）": "Demerits (Damage Negation)",
    "減益（行動）": "Demerits (Action)",
    "其他": "Other",
    "專屬遺物": "Unique relics only",
    "介面語言（詞條名稱同步切換）": "Interface language (effect names switch too)",
    "⤨ 抽個合法組合": "⤨ Random legal combo",
    "清除": "Clear",
    "合法性檢查": "Legality check",
    "遊戲中的排列順序": "Order shown in game",
    "套用範圍": "Scopes to apply",
    "原版 regulation.bin（基準）": "Vanilla regulation.bin (baseline)",
    r"例：C:\Program Files (x86)\Steam\steamapps\common\ELDEN RING NIGHTREIGN\Game\regulation.bin":
        r"e.g. C:\Program Files (x86)\Steam\steamapps\common\ELDEN RING NIGHTREIGN\Game\regulation.bin",
    "瀏覽…": "Browse…",
    "偵測": "Detect",
    "載入": "Load",
    "尚未載入。即時寫入與匯出需要原版 regulation.bin。": "Not loaded. Live writing and export need the vanilla regulation.bin.",
    "▶ 模擬結果": "▶ Simulate",
    "⚡ 寫入遊戲記憶體（即時）": "⚡ Write to game memory (live)",
    "↺ 還原遊戲記憶體": "↺ Restore game memory",
    "遊戲&&EAC狀態偵測": "Game && EAC status",
    "或另存修改後的 regulation.bin（給 me3 等 mod 載入器用）": "Or save a modified regulation.bin (for mod loaders such as me3)",
    "💾 匯出": "💾 Export",
    "寫入": "Write",
    "模擬結果": "Simulation",
    "備份": "Backup",
    "🗂 立即備份": "🗂 Back up now",
    "開啟備份資料夾": "Open backup folder",
    "寫入前自動備份（每次開啟工具後的第一次寫入）": "Back up automatically before writing (first write after starting the tool)",
    "備份資料夾：": "Backup folder: ",
    "按「模擬結果」查看每種遺物會抽出什麼。": "Press \"Simulate\" to see what each relic type will roll.",
    "往上移（提高優先順序）": "Move up (higher priority)",
    "細膩／端正／遼闊都會有": "Present on Delicate / Polished / Grand",
    "端正／遼闊會有": "Present on Polished / Grand",
    "只有遼闊會有": "Grand only",
    "搜尋名稱、英文或 ID…（↑↓ 選擇，Enter 確定）": "Search by name, other-language name or ID… (↑↓ to move, Enter to pick)",
    "詞條 {n}": "Effect {n}",
    "負面詞條 {n}": "Curse {n}",
    "選擇{title}": "Choose {title}",
    "選擇{title}…": "Choose {title}…",
    "選擇詞條 {n} 的負面詞條": "Choose the curse for effect {n}",
    "此詞條必定附帶 1 條負面詞條（可指定，留空＝隨機）": "This effect always carries 1 curse (choose one, or leave empty for random)",
    "空槽也可只指定負面詞條：它會配在遊戲隨機抽到的 A 池詞條上（可留空）":
        "An empty slot may also hold only a curse: it attaches to a pool-A effect the game rolls (may be left empty)",
    "選擇負面詞條（可留空）…": "Choose a curse (optional)…",
    "選擇負面詞條（可留空）": "Choose a curse (optional)",
    "已在{where}": "Already in {where}",
    "與{where}互斥": "Exclusive with {where}",
    "A池·需詛咒": "Pool A · needs curse",
    "B/C池": "Pool B/C",
    "一般遺物：e1 放最想要的詞條。寫入後 細膩＝e1、端正＝e1＋e2、遼闊＝e1＋e2＋e3（100%）。只選 1～2 條時，其餘槽位隨機但不會與所選詞條衝突。":
        "Normal relics: put the effect you want most in e1. After writing, Delicate = e1, Polished = e1 + e2, "
        "Grand = e1 + e2 + e3 (100%). With only 1-2 effects chosen, the other slots stay random but never "
        "conflict with your choices.",
    "深夜遺物：模板（AAA／AB…）由遊戲決定，只能做到高機率。A 池詞條必定附帶負面詞條；B／C 池詞條不帶。空槽可以只指定負面詞條（配在隨機 A 池詞條上）。":
        "Deep relics: the template (AAA / AB …) is decided by the game, so only a high probability is possible. "
        "Pool-A effects always carry a curse; pool-B/C effects do not. An empty slot may hold only a curse "
        "(attached to a random pool-A effect).",
    "未選擇": "Nothing chosen",
    "合法": "Legal",
    "不合法": "Not legal",
    "即時寫入：遊戲需以關閉 EAC 的方式啟動（例如 me3）並進入圓桌廳堂；重開遊戲即恢復原狀。權限不足時請以系統管理員身分執行。":
        "Live writing: start the game with EAC disabled (e.g. via me3) and enter Roundtable Hold; restarting the game "
        "restores everything. Run as administrator if permissions are insufficient.",
    "即時寫入只能在 Windows 上使用（目前平台：{platform}）。": "Live writing only works on Windows (current platform: {platform}).",
    "遊戲 regulation.bin：": "Game regulation.bin: ",
    "找不到遊戲的 regulation.bin（請在「寫入」頁填入路徑）": "The game's regulation.bin was not found (enter the path on the Write tab)",
    "遊戲存檔：": "Game save: ",
    "帳號": "account",
    "找不到遊戲存檔（%APPDATA%\\Nightreign）": "Game save not found (%APPDATA%\\Nightreign)",
    "備份位置：": "Backup location: ",
    "本次已備份：": "Backed up this session: ",
    "{name}　{reason}・{n} 個檔案・{mb:.1f} MB": "{name}  {reason} · {n} file(s) · {mb:.1f} MB",
    "手動": "manual",
    "寫入前自動": "auto before write",
    "・{n} 個失敗": " · {n} failed",
    "尚無備份": "No backups yet",
    "空槽（非法遺物）": "Empty slot (illegal relic)",
    "含 {n} 條所選詞條：{pct:.0f}%": "Contains {n} chosen effect(s): {pct:.0f}%",
    "詛咒：": "Curse: ",
    "…另有 {n} 種結果": "…and {n} more outcome(s)",
    "選擇原版 regulation.bin": "Choose the vanilla regulation.bin",
    "regulation.bin (*.bin);;所有檔案 (*)": "regulation.bin (*.bin);;All files (*)",
    "另存 regulation.bin": "Save regulation.bin as",
    "模擬完成：套用 {n} 個來源、修改 {rows} 列（尚未寫入）": "Simulation done: {n} source(s) applied, {rows} row(s) modified (not written yet)",
    "寫入遊戲記憶體": "Write to game memory",
    "確定要把目前的選擇寫入執行中的遊戲嗎？\n（遊戲需以關閉 EAC 的方式啟動；重開遊戲即恢復原狀）":
        "Write the current selection into the running game?\n(The game must be started with EAC disabled; restarting the game restores everything.)",
    "已備份 {n} 個檔案（{mb:.1f} MB）到 {dir}": "Backed up {n} file(s) ({mb:.1f} MB) to {dir}",
    "我已了解並同意，風險自負": "I understand and agree; use at my own risk",
    "不同意並離開": "Disagree and exit",
    "關閉": "Close",
    "發生錯誤": "An error occurred",
    "{err}\n\n詳細內容已寫入 {path}": "{err}\n\nDetails were written to {path}",

    "無法啟動遺物詞條抽選：\n\n{text}\n\n（記錄檔：{log}）": "Cannot start the relic effect selector:\n\n{text}\n\n(log file: {log})",

    # ---- ui/app.js
    "搜尋名稱、英文或 ID…": "Search by name, other-language name or ID…",
    "沒有符合的詞條": "No matching effects",
    "還有 {n} 條，請輸入關鍵字縮小範圍": "{n} more; type a keyword to narrow down",
    "1.03／DLC 新詞條：1.02 舊池商店抽不到；未擁有 DLC 時出擊獎勵抽不到":
        "New 1.03/DLC effect: not in the 1.02 old shop pool; expedition rewards cannot roll it without the DLC",
    "往下移": "Move down",
    "即時寫入只能在 Windows 上使用（目前平台：{platform}）。遊戲需以關閉 EAC 的方式啟動（例如 me3）。":
        "Live writing only works on Windows (current platform: {platform}). Start the game with EAC disabled (e.g. via me3).",
    "即時寫入：遊戲需以關閉 EAC 的方式啟動（例如 me3）並進入圓桌廳堂；重開遊戲即恢復原狀。若權限不足，請以系統管理員身分執行。":
        "Live writing: start the game with EAC disabled (e.g. via me3) and enter Roundtable Hold; restarting the game "
        "restores everything. Run as administrator if permissions are insufficient.",
    "含 {n} 條所選詞條：{pct}%": "Contains {n} chosen effect(s): {pct}%",
    "找不到遊戲的 regulation.bin（請在上方填入路徑）": "The game's regulation.bin was not found (enter the path above)",
    "　{reason}・{n} 個檔案・{mb} MB": "  {reason} · {n} file(s) · {mb} MB",
    "錯誤": "Error",
    "你沒有同意免責聲明，無法使用本工具。請關閉此頁面與伺服器視窗。":
        "You did not accept the disclaimer, so the tool cannot be used. Close this page and the server window.",
    "已儲存設定": "Settings saved",
    "尚未載入。即時寫入與匯出需要原版 regulation.bin（遊戲資料夾 Game\\regulation.bin）。":
        "Not loaded. Live writing and export need the vanilla regulation.bin (Game\\regulation.bin in the game folder).",
    "確定要把目前的選擇寫入執行中的遊戲嗎？\n（遊戲需以關閉 EAC 的方式啟動；重開遊戲即恢復原狀）":
        "Write the current selection into the running game?\n(The game must be started with EAC disabled; restarting the game restores everything.)",
    "初始化失敗：": "Initialization failed: ",

    # ---- ui/index.html
    "NIGHTREIGN RELIC GACHA 黑夜君臨 遺物詞條抽選": "NIGHTREIGN RELIC GACHA – Relic Effect Selector",
    "選擇詞條 → 檢查合法性 → 寫入遊戲機率（即時或產生 regulation.bin）":
        "Choose effects → check legality → write the game's odds (live, or produce a regulation.bin)",
    "備份（遊戲的 regulation.bin ＋ 存檔 → 工具資料夾\\Backup）": "Backup (the game's regulation.bin + save → tool folder\\Backup)",
    "遊戲&EAC狀態偵測": "Game & EAC status",
    "例：D:\\mods\\relic\\regulation.bin": "e.g. D:\\mods\\relic\\regulation.bin",
    "僅供離線、關閉 EAC 時使用；可能導致存檔損毀或帳號被封鎖，風險自負。":
        "Offline use only, with EAC disabled. May corrupt your save or get your account banned. Use at your own risk.",
    "不同意": "Disagree",

    # ---- shared UI enhancements (presets, badges, search, relic preview, tabs)
    "⚠ 詞條或設定已變更，以下為舊模擬結果，請重新按「模擬結果」":
        "⚠ Effects or settings changed; the simulation below is outdated — press \"Simulate\" again",
    "儲存": "Save",
    "儲存常用配裝": "Save preset",
    "全部": "All",
    "共 {n} 條": "{n} total",
    "詞條池": "Pool",
    "重設篩選": "Reset filters",
    "↑↓ 移動　Enter 選擇　Esc 取消": "↑↓ Move   Enter Pick   Esc Cancel",
    "刪除": "Delete",
    "刪除目前選擇的常用配裝": "Delete the selected preset",
    "取消": "Cancel",
    "將目前詞條儲存為常用配裝": "Save current effects as a preset",
    "尚無常用配裝": "No presets yet",
    "已儲存配裝：{name}": "Saved preset: {name}",
    "已刪除配裝：{name}": "Deleted preset: {name}",
    "已載入": "Loaded",
    "常用配裝": "Presets",
    "往下移（降低優先順序）": "Move down (lower priority)",
    "搜尋名稱、英文、ID 或空白分隔多關鍵字…（↑↓ 選擇，Enter 確定）":
        "Search by name, other-language name, ID, or space-separated keywords… (↑↓ to move, Enter to pick)",
    "搜尋名稱、英文、ID 或空白分隔多關鍵字…":
        "Search by name, other-language name, ID, or space-separated keywords…",
    "操作紀錄": "Activity log",
    "未載入": "Not loaded",
    "清除紀錄": "Clear log",
    "確定": "OK",
    "請先選擇至少 1 個詞條再儲存配裝": "Choose at least 1 effect before saving a preset",
    "請嘗試其他關鍵字或切換篩選條件": "Try different keywords or switch the filter",
    "選擇常用配裝…": "Choose a preset…",
    "選擇詞條後可預覽遊戲內的排列順序": "Choose effects to preview the in-game display order",
    "配裝名稱：": "Preset name:",
    "輸入配裝名稱…": "Enter preset name…",
    "需先載入原版 regulation.bin": "Load the vanilla regulation.bin first",

    # save audit tab
    "存檔檢查": "Save check",
    "🔍 檢查存檔": "🔍 Check save",
    "選擇存檔": "Choose save file",
    "Nightreign 存檔 (*.sl2 *.co2);;所有檔案 (*)": "Nightreign save (*.sl2 *.co2);;All files (*)",
    "例：%APPDATA%\\Nightreign\\<SteamID>\\NR0000.sl2": "e.g. %APPDATA%\\Nightreign\\<SteamID>\\NR0000.sl2",
    "只列出有問題的遺物": "Only list relics with problems",
    "只讀取存檔，不會修改。依本工具內建的遊戲資料判斷，結果僅供參考。":
        "The save is only read, never modified. Judged with the game data bundled with this tool; for reference only.",
    "選擇存檔後按「檢查存檔」，列出存檔中不合法的遺物。":
        "Choose a save and press \"Check save\" to list the illegal relics in it.",
    "請先選擇存檔（NR0000.sl2）": "Choose a save file first (NR0000.sl2)",
    "無法讀取存檔: {e}": "Cannot read the save: {e}",
    "存檔：": "Save: ",
    "存檔中沒有角色欄位": "The save has no character slots",
    "欄位 {n}：{name}": "Slot {n}: {name}",
    "（無名稱）": "(no name)",
    "{total} 件遺物，不合法 {bad} 件、需注意 {warn} 件": "{total} relics, {bad} illegal, {warn} to note",
    "存檔檢查：{total} 件遺物，不合法 {bad} 件、需注意 {warn} 件": "Save check: {total} relics, {bad} illegal, {warn} to note",
    "此欄位的 MD5 校驗不符（存檔可能損壞或被修改過）": "This slot's MD5 checksum does not match (the save may be damaged or modified)",
    "找不到背包清單，已列出所有遺物紀錄（可能包含已賣掉的遺物）":
        "Inventory list not found; all relic records are listed (may include sold relics)",
    "沒有發現不合法的遺物": "No illegal relics found",
    "（沒有符合條件的遺物）": "(no matching relics)",
    "另有 {n} 筆已不在背包中的遺物紀錄（賣掉或分解後殘留），已略過":
        "{n} more relic record(s) are no longer in the inventory (left over after selling) and were skipped",
    "深夜": "Deep",
    "遺物 ID {id} 不是遊戲會發放的遺物（測試／道具 row 或不存在的 ID）":
        "Relic ID {id} is not a relic the game gives out (test / item row or nonexistent ID)",
    "遺物 ID {id} 是收藏紀錄用的 row（20000–30035），遊戲不會發放，常見於作弊器":
        "Relic ID {id} is a collection-record row (20000–30035) the game never gives out; common in cheat tools",
    "唯一遺物的固定詞條被修改：應為 {want}，實際為 {got}": "Fixed effects of a unique relic were changed: expected {want}, found {got}",
    "唯一遺物不會有負面詞條: {names}": "Unique relics have no curses: {names}",
    "唯一遺物重複持有 {n} 件": "Unique relic owned {n} times",
    "重複持有 {n} 件；1.03.2 以前可因 bug 重複取得，可能是正常遊玩的結果":
        "Owned {n} times; before 1.03.2 a bug could give duplicates, so this may come from normal play",
    "正面詞條之間有空槽（空槽只能在最後）": "Empty slot between effects (empty slots may only be at the end)",
    "詞條數 {n} 與遺物尺寸不符（應為 {size} 條）": "{n} effect(s) does not match the relic size (should be {size})",
    "負面詞條出現在正面欄位: {names}": "Curse in a positive effect slot: {names}",
    "不在深夜遺物詞條池（權重 0 或不在表內）: {names}": "Not in the deep relic effect pools (weight 0 or not in the table): {names}",
    "{names} 只在 {other} 池，這件遺物的版本照理只抽 {own} 池（可能只是 ID 與實際模板不同）":
        "{names} is only in pool {other}, but this relic's version should roll pool {own} (the ID may just differ from the real template)",
    "第 {row} 列的負面欄位放了正面詞條: {name}": "Row {row}: a positive effect in the curse slot: {name}",
    "第 {row} 列沒有正面詞條，卻有負面詞條": "Row {row} has a curse but no effect",
    "第 {row} 列 {name} 是 A 池（需詛咒）詞條，必須搭配負面詞條": "Row {row}: {name} is a pool-A (curse-requiring) effect and must carry a curse",
    "第 {row} 列 {name} 不是 A 池詞條，不會帶負面詞條": "Row {row}: {name} is not a pool-A effect and cannot carry a curse",
    "1.02 舊池": "1.02 old pool",
    "一般遺物詞條池": "normal relic effect pool",
    "不在{where}（Boss 專屬／深夜專屬／未實裝）: {names}": "Not in the {where} (boss-only / deep-only / unused): {names}",
    "一般遺物不會有負面詞條: {names}": "Normal relics have no curses: {names}",
    "詞條重複: {names}": "Duplicate effects: {names}",
    "{a} ↔ {b} 屬於同一互斥組 {c}": "{a} ↔ {b} are in the same compatibility group {c}",
    "詞條順序錯誤：應依 (sortId, ID) 排成 {order}": "Wrong effect order: by (sortId, ID) it should be {order}",
}
