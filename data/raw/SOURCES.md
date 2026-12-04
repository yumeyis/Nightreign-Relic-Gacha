# Raw data sources (fetched 2026-12-04)

- `Param/*.csv`, `Text/en_US`, `Text/zh_CN`: BlueWhiteCloud/nightreign-relic-build-tool @ aa4abda (2026-10-07), `relic_viewer/Resources/`
  (byte-identical Param CSVs also in alfizari/Elden-Ring-Nightreign-Save-Editor `src/Resources/Param/`)
- `Text/zh_TW`: alfizari/Elden-Ring-Nightreign-Save-Editor (main, 2026-06-05), `src/Resources/Text/zh_TW/`

Game version: Regulation 1.03.4 (App 1.03.2, 2026-01-15) — the dump has the 1.03.2/1.03.4 AttachEffectParam values
and the EquipParamAntique rows 7900000–7900015 added in 1.03.4. Regulation 1.03.5 (2026-03-31 hotfix) changed none of
AttachEffectParam, AttachEffectTableParam, EquipParamAntique, AntiqueStandParam or ItemTableParam (Smithbox
`Upgrader Diffs/10340000-10350000.json`), so this data equals the latest regulation for relics.

Column note: the CSVs use an older paramdef. `AttachEffectParam.overrideEffectId` == Smithbox `effectSortId` (sort key).
To refresh after a game patch, re-export these params/FMGs (e.g. with Smithbox) and rerun `tools/build_data.py`.

## Licenses

- BlueWhiteCloud/nightreign-relic-build-tool — MIT, Copyright (c) 2026 BlueWhiteCloud
- alfizari/Elden-Ring-Nightreign-Save-Editor — MIT, Copyright (c) 2024 Ahmed

Full license texts: [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md).
The underlying game data and text are © FromSoftware, Inc. / Bandai Namco Entertainment Inc. and are not covered
by this project's license.
