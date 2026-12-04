# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Disclaimer shown on first start (both UIs) and before writes. Keep in sync with DISCLAIMER.md.

Bump VERSION when the text changes materially: users are asked to accept it again. (Adding or fixing a
translation is not a material change.) The Traditional Chinese constants are the source texts; the English ones
(*_EN) mirror the English section of DISCLAIMER.md. Use texts(lang) to pick one.
"""

VERSION = "1"

TITLE = "免責聲明（請先閱讀）"

TEXT = """本工具是非官方的玩家作品，與 FromSoftware 及 Bandai Namco 無關。請審慎使用，風險由你自行承擔。

1. 帳號風險：遊戲使用 Kernel 級 Easy Anti-Cheat。修改遊戲記憶體或檔案、持有無法正常取得的遺物，可能違反服務條款，導致帳號受限、停權或永久封鎖。
2. 存檔風險：使用期間產生的遺物會永久寫入存檔。程式錯誤、遊戲更新、當機或非法遺物，可能造成存檔損毀、進度或道具遺失，或存檔無法使用。
3. 遊戲穩定性：修改後可能出現非預期的行為、錯誤或當機。
4. 不提供任何擔保：本工具依現狀提供。因使用或無法使用本工具造成的任何損失（包括存檔、道具、帳號或遊戲使用權），作者與貢獻者概不負責（GPL-3.0 第 15–16 條）。
5. 你須自行負責如何使用本工具，以及遵守遊戲服務條款與當地法律。

強烈建議：只在離線、關閉 EAC 時使用；每次使用前備份 regulation.bin 與存檔（本工具會在第一次寫入前自動備份）；上線前重開遊戲或還原原版檔案；不要製作非法遺物，也不要分享修改過的檔案。

完整內容見 DISCLAIMER.md。"""

SHORT = "僅供離線、關閉 EAC 時使用；可能導致存檔損毀或帳號被封鎖，風險自負。"

WRITE_WARNING = ("寫入後產生的遺物會永久存在存檔中；可能導致存檔損毀或帳號被封鎖，風險由你自行承擔。"
                 "請確認遊戲以關閉 EAC 的方式啟動，並已備份存檔。")


TITLE_EN = "Disclaimer (please read first)"

TEXT_EN = """This tool is an unofficial fan project, not affiliated with FromSoftware or Bandai Namco. Use it at your own risk.

1. Account risk: the game uses kernel-level Easy Anti-Cheat. Modifying game memory or files, or owning relics that cannot be obtained normally, may violate the Terms of Service and can lead to account restrictions, soft bans or permanent bans.
2. Save data risk: relics created while the tool is active are written to your save permanently. Bugs, game updates, crashes or illegal relics may corrupt your save, cause loss of progress or items, or make the save unusable.
3. Game stability: modified roll tables or memory may cause unexpected behaviour, errors or crashes.
4. No warranty: the tool is provided "AS IS". The authors and contributors are not liable for any loss arising from its use or inability to use it, including loss of save data, items, accounts or game access (GPL-3.0 sections 15-16).
5. Your responsibility: you alone are responsible for how you use the tool and for complying with the game's Terms of Service and local law.

Strongly recommended: use it offline only, with EAC disabled; back up regulation.bin and your save before every use (the tool backs up automatically before the first write); restart the game or restore the original files before going online; do not create illegal relics and do not share modified files.

See DISCLAIMER.md for the full text."""

SHORT_EN = "Offline use only, with EAC disabled. May corrupt your save or get your account banned. Use at your own risk."

WRITE_WARNING_EN = ("Relics created after writing are permanent in your save; this may corrupt the save or get your account banned, "
                    "at your own risk. Make sure the game was started with EAC disabled and that you have backed up your save.")


def texts(lang: str) -> dict:
    """Disclaimer texts for a UI language ('en' or 'zh_tw')."""
    if lang == "en":
        return {"title": TITLE_EN, "text": TEXT_EN, "short": SHORT_EN, "writeWarning": WRITE_WARNING_EN}
    return {"title": TITLE, "text": TEXT, "short": SHORT, "writeWarning": WRITE_WARNING}
