<div align="center">

# Nightreign Relic Gacha

**Relic effect selector, legality checker and `AttachEffectTableParam` editor for ELDEN RING NIGHTREIGN**

Pick the relic effects you want, check that the combination is legal, then make the game roll exactly that relic —
by writing the roll tables straight into the running game (like Smithbox's F5 param reload) or into a modded `regulation.bin`.

**English** | [繁體中文](README.zh-TW.md)

[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![Platform: Windows](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white)
![UI: PySide6](https://img.shields.io/badge/UI-PySide6%20%2F%20Qt%206-41CD52?logo=qt&logoColor=white)
![Game: v1.03 + DLC](https://img.shields.io/badge/game%20data-v1.03%20%2B%20DLC-c9a45c)

<img src="docs/images/en/screenshot-normal.png" alt="Relic selector — normal relic with simulation results" width="860">

</div>

> [!WARNING]
> **Unofficial fan tool — use at your own risk. Use offline only.** Editing game memory or `regulation.bin`
> requires launching the game **without Easy Anti-Cheat** (for example with [me3](https://github.com/garyttierney/me3)).
> It may **corrupt your save** or get your **account restricted or banned**; the authors accept no liability.
> Always keep backups (the tool makes them for you). Read the full **[Disclaimer](DISCLAIMER.md)** before use.

---

## Contents

- [Features](#features)
- [Download & quick start](#download--quick-start)
- [Usage](#usage)
- [Relic rules documentation](#relic-rules-documentation)
- [Development](#development)
- [FAQ](#faq)
- [Contributing](#contributing) · [Credits](#credits) · [Disclaimer](#disclaimer) · [License](#license)

## Features

- **Effect picker** for normal and Deep of Night relics — search by Traditional Chinese, English, Simplified Chinese or ID,
  filter by hero and by category (Attributes, Attack Power, Starting Armament, …) at the same time; conflicting
  effects are greyed out with the reason.
- **English / 繁體中文 interface** — follows the system language on first start (English when it cannot be
  determined), switchable from the language box in the top-right corner; the choice is remembered in
  `settings.json`. Effect names follow the interface language.
- **Instant legality check** against the game's rules (rollable pool, duplicate IDs, compatibility groups, curse rules,
  per-source availability, DLC) and a preview of the **in-game display order**. Once your `regulation.bin` is loaded,
  the check uses *your* game version's actual weights.
- **Deterministic normal relics** — Delicate = e1, Polished = e1+e2, Grand = e1+e2+e3, **100 %**, for the shop
  Scenic Flatstones and all 10 expedition-reward groups.
- **Deep of Night relics** at ~94–98 % per matching template, with curses, and never an empty (illegal) slot.
- **Roll simulator** that follows the game's algorithm and shows what every relic size / deep template will roll.
- **Live write into the running game** (Python port of Smithbox's *Param Reloader*): no file is overwritten and a
  game restart restores everything. Every row is verified against your `regulation.bin` before anything is written.
- **Export a modded `regulation.bin`** for mod loaders such as me3 (AES-256-CBC + DCX_ZSTD + BND4, edited in place).
- **Save check** (read-only) — reads `NR0000.sl2` and lists every relic that is illegal (bad relic ID, effects
  outside the pool, duplicates / compatibility groups, wrong order, curse pairing, modified or duplicated unique relics),
  per character slot.
- **Relic library & relic combinations** — a collapsible panel next to the selector lists the relics in your save with
  their own filters (normal / deep, color, effect category, Nightfarer, favorites, issues, used / unused). Plan
  combinations of a vessel's 3 normal + 3 deep slots: slot colors, normal / deep slots, non-stacking effects and
  other Nightfarers' effects are checked, and every relic shows which combinations use it. Combinations are kept in
  `combos.json` and can be exported / imported as JSON to share; they never touch the save. The *In-game* tab lists the
  relics each Nightfarer has **equipped** and the **presets saved in the game** (read-only; copy single relics or the
  whole set into your own combinations, or export it).
- **Automatic backups** of the game's `regulation.bin` and your save folder (`%APPDATA%\Nightreign`) before the first
  write; the Steam install and save location are detected automatically.
- **Two Windows releases** — a single `.exe`, or a portable folder; no Python or Visual C++ runtime needed either way. A browser-based UI is included too.
- **Bilingual data and in-depth docs**: every relic and effect in EN / 繁中 / 简中 plus fully sourced rule documentation.

<details>
<summary><b>More screenshots</b></summary>
<br>

| Effect picker | Deep of Night relic with curses |
|---|---|
| <img src="docs/images/en/screenshot-picker.png" alt="Effect picker dialog" width="420"> | <img src="docs/images/en/screenshot-deep.png" alt="Deep relic simulation" width="420"> |

| Relic library: in-game combinations from the save | Save check |
|---|---|
| <img src="docs/images/en/screenshot-library.png" alt="In-game tab of the relic library panel" width="420"> | <img src="docs/images/en/screenshot-save-check.png" alt="Save check tab" width="420"> |

</details>

## Download & quick start

1. From the [**latest release**](../../releases/latest) download **one** of:

   | File | What it is |
   |---|---|
   | `NightreignRelicGacha-*-win64.exe` | **Single file** — put it in its own folder and double-click. Settings, `logs\` and `Backup\` are created next to it. Starts a little slower (it unpacks itself each time). |
   | `NightreignRelicGacha-*-win64.zip` | **Portable folder** — unzip anywhere you can write to (not `Program Files`) and double-click `Start-RelicGacha.bat`. Starts faster; includes the CLI. |

   Verify downloads with `SHA256SUMS.txt`. The files are not code-signed, so Windows SmartScreen may show
   *"Windows protected your PC"* — choose *More info → Run anyway*.
2. Start the app.
3. The *Write* tab detects the game's `Game\regulation.bin` — press **Load**.
4. Choose effects → check **✓ Legal** → **▶ Simulate** → **⚡ Write to game memory (live)** or **💾 Export**.
5. Buy Scenic Flatstones / finish an expedition and enjoy your relic. Restart the game to undo live changes.

| Single exe | Portable folder | Purpose |
|---|---|---|
| `…-win64.exe` | `Start-RelicGacha.bat` | Desktop app (PySide6) — main UI |
| `…-win64.exe --web` | `Start-WebUI.bat` | Browser UI at `http://127.0.0.1:8765/` |
| — | `Start-RelicGacha-Console.bat` | Desktop app with a console window for troubleshooting |
| — | `regtool.bat` | Command-line tool |

Startup errors are written to `logs\error.log` (next to the exe, or `app\logs\` in the portable folder).

> [!NOTE]
> Live writing needs the game started **without EAC** and loaded into the Roundtable Hold. The tool checks the
> EAC service and process list first and **refuses to touch the game while EAC is running** (see *Game & EAC status*
> or `regtool eac` for the diagnosis). If you get `OpenProcess failed`, run the launcher as administrator.

## Usage

1. **Select effects.** For normal relics, put the effect you want most in **e1** — it appears on every relic size.
   For deep relics, an A-pool effect always carries one curse; you may pick it or leave it random.
2. **Check legality.** The right panel lists every rule (R1–R6), the in-game order and which sources can roll the combination.
3. **Choose scopes** — shop (1.03 / 1.02 pool), expedition rewards, deep relics (1.02 A+B / 1.03 A+C).
4. **Simulate** to see the outcome for every relic size or deep template.
5. **Write**:
   - **Live** — patches the running game's memory. Restart the game (or press *Restore game memory*) to undo.
   - **Export** — saves a modded `regulation.bin`; load it with a mod loader such as me3 instead of overwriting the game file.
6. **Backups** — before the first write of each session the tool copies `Game\regulation.bin` and
   `%APPDATA%\Nightreign` to `Backup\<timestamp>\` next to the launcher (with a SHA-256 manifest). Use *Back up now*
   for a manual backup.
7. **Save check** — on the *Save check* tab, pick your `NR0000.sl2` (detected automatically) and press *Check save*.
   The save is only read; illegal relics are listed per character slot with the reasons.
8. **Relic library & combinations** — press *☰ Relic library* (top left), then *Read save* (the save of the *Save
   check* tab) or *Open…* to choose a save file. Pick a relic to see
   which combinations use it, *Add to combination…*, or *Open in selector* to roll its effects. On the
   *My combinations* tab choose a Nightfarer and vessel, click a slot to pick a relic from the save, and use *More* to
   rename, duplicate, delete, import or export. A shared combination shows which relics you own (identical effects
   only). The *In-game* tab shows the game's presets and each Nightfarer's equipped relics:
   *+* on a slot copies that relic into one of your combinations, *More* copies the whole set or exports it.

## Relic rules documentation

Everything the tool knows is documented and sourced (in Traditional Chinese):

| Document | Topic |
|---|---|
| [relic-rules.md](docs/relic-rules.md) | **Overview**: generation algorithm and legality rules R1–R7 |
| [normal-relics.md](docs/normal-relics.md) | Normal relics — shop & expedition rewards, ID encoding, per-slot weights, 10 reward groups, odds |
| [deep-relics.md](docs/deep-relics.md) | Deep of Night relics — A/B/C pools, templates, 1.02 vs 1.03, DLC |
| [deep-relic-curses.md](docs/deep-relic-curses.md) | Curses — pairing rules, all 24 curses, odds |
| [unique-relics.md](docs/unique-relics.md) | Unique / fixed-effect relics and illegal ID ranges |
| [effect-mechanics.md](docs/effect-mechanics.md) | Compatibility groups, sort order, non-stacking groups, hero-only effects, vessel slots |
| [relic-tables.md](docs/relic-tables.md) | Table catalogue, forcing strategy, regtool & live editing |
| [save-audit.md](docs/save-audit.md) | Reading relics from a save, the save check, and what else makes a relic illegal |
| [relic-list.md](docs/relic-list.md) | Every relic and effect in EN / 繁中 / 简中 (generated) |

## Development

How it works, the regtool command-line tool, setup, build commands, tests and project structure: see [docs/development.md](docs/development.md) (in Traditional Chinese).

## FAQ

<details>
<summary><b>Will I get banned?</b></summary>

Nightreign uses kernel-level Easy Anti-Cheat. Only use this tool offline with EAC disabled, restore the original
files (or restart the game) before playing online, and never create illegal relics. You use it at your own risk.
</details>

<details>
<summary><b>The game updated — what now?</b></summary>

Load the new original `regulation.bin`; the legality check and all writes use its actual weights. If live writing
reports "AOB not found" or a row mismatch, wait for an update or pass a newer Smithbox *Param Reloader* offsets
file with `--offsets`.
</details>

<details>
<summary><b>Why is a deep relic not 100 %?</b></summary>

The deep template (AAA, AB, …) is chosen by the drop tables, and all A slots share one table, so the tool can only
make your effects dominate each draw. Which curse pairs with which A effect cannot be controlled when there are
two or more. See [deep-relic-curses.md](docs/deep-relic-curses.md).
</details>

<details>
<summary><b>How do I restore my save?</b></summary>

Close the game, then copy `Backup\<timestamp>\regulation.bin` back to the game's `Game\` folder and the contents of
`Backup\<timestamp>\save\` back to `%APPDATA%\Nightreign`.
</details>

## Contributing

Bug reports, rule corrections and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[Code of Conduct](CODE_OF_CONDUCT.md). Security issues: [SECURITY.md](SECURITY.md).

## Credits

- [Smithbox](https://github.com/vawser/Smithbox) (GPL-3.0) — param definitions, annotations, SoulsFormats and the Param Reloader this tool ports.
- [BlueWhiteCloud/nightreign-relic-build-tool](https://github.com/BlueWhiteCloud/nightreign-relic-build-tool) and
  [alfizari/Elden-Ring-Nightreign-Save-Editor](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor) (MIT) — param and text dumps.
- [sganggs/nightreign-relic-checker](https://github.com/sganggs/nightreign-relic-checker), [dremary/Night-vassal](https://github.com/dremary/Night-vassal),
  [goblock2021/RelicPicker](https://github.com/goblock2021/RelicPicker), [my-missy.com](https://my-missy.com/nightreign-relics)
  and the community wikis — research references.
- [Aaryam-S/Nightreign-Relic-Manager](https://github.com/Aaryam-S/Nightreign-Relic-Manager), [cetusk/ERN_RelicForge](https://github.com/cetusk/ERN_RelicForge)
  and [HogChampTV/nightreign-relic-optimizer](https://github.com/HogChampTV/nightreign-relic-optimizer) — save format references (facts only).

## Disclaimer

This tool is provided **"as is", without warranty of any kind**. Using it may violate the game's Terms of Service and
may result in **save corruption, loss of items or progress, or account restrictions / bans**. You use it entirely
at your own risk; the authors and contributors are not liable for any damage or loss. Both apps ask you to accept
the disclaimer on first start. Full text (English / 繁體中文): **[DISCLAIMER.md](DISCLAIMER.md)**.

## License

Copyright (C) 2026 yumeyis

This project is licensed under the **[GNU General Public License v3.0](LICENSE)** (GPL-3.0-only), because parts of it
are ported from Smithbox (GPL-3.0). Third-party code, data and bundled software are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

ELDEN RING NIGHTREIGN and all related names, text and data are © FromSoftware, Inc. / Bandai Namco Entertainment Inc.
This is an unofficial fan project, not affiliated with or endorsed by them.
