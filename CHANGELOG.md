# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-12-04

First public release.

### Added
- PySide6 desktop UI (main) and browser UI for selecting relic effects, with instant legality checks
  (rollable pool, duplicate IDs, compatibility groups, curse rules, per-source availability, DLC), in-game order
  preview, presets and a relic preview.
- English / 繁體中文 interface: follows the system language on first start (English when it cannot be determined);
  the choice is stored in `settings.json`. Effect names follow the interface language.
- Deterministic forcing of normal relics (shop Scenic Flatstones 1.02 / 1.03 pools, all 10 expedition-reward groups).
- Deep of Night relics forced with high probability, with curses; curses can also land on randomly rolled A-pool
  effects (limit `3 − chosen B/C effects`). Never leaves an empty (illegal) slot.
- `chanceWeight` and `chanceWeight_dlc` planned separately, so relics are legal with and without the DLC; without
  the DLC the 1.03 shop pool is reported as unavailable and skipped.
- Every plan is verified before writing: in both DLC states, no template can roll an effect vanilla cannot and no
  slot can be left empty. Unknown effects in the loaded `regulation.bin` or a modified baseline are refused.
- Roll simulator following the game's algorithm.
- `regulation.bin` reader/writer (AES-256-CBC, DCX ZSTD/DFLT, BND4, PARAM) with in-place editing — Python port of
  Smithbox/SoulsFormats.
- Live editing of the running game's `AttachEffectTableParam` (Windows) — Python port of Smithbox's Param Reloader,
  with row-by-row verification against the baseline file.
- Easy Anti-Cheat check before every live operation: refuses without opening the game process if EAC is active
  (*遊戲&EAC狀態偵測* / `regtool eac`).
- Automatic Steam install / save folder detection and backups of `regulation.bin` and saves.
- `regtool` command-line tool (info, selftest, dump, export/import CSV, set, force, eac, live-*).
- Two Windows releases: single-file `NightreignRelicGacha-*-win64.exe` (PyInstaller) and portable
  `NightreignRelicGacha-*-win64.zip` (embeddable CPython with a trimmed, dependency-verified PySide6), plus
  `SHA256SUMS.txt`.
- Disclaimer (English / 繁體中文) accepted on first start of both UIs.
- Relic data in EN / 繁中 / 简中 and sourced documentation of all relic rules and mechanics.

[Unreleased]: ../../compare/v1.0.0...HEAD
[1.0.0]: ../../releases/tag/v1.0.0
