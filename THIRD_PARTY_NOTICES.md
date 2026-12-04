# Third-Party Notices

Nightreign Relic Gacha is licensed under the **GNU General Public License v3.0 only** (see [`LICENSE`](LICENSE)).
This file lists third-party code, data and software that the project is derived from, redistributes, or bundles,
together with their licenses.

---

## 1. Code this project is derived from

### Smithbox (incl. its SoulsFormats / Andre.Formats libraries) — GPL-3.0

- Upstream: <https://github.com/vawser/Smithbox> — License: GNU General Public License v3.0
- The following modules are Python ports (translations) of Smithbox code and are therefore distributed under
  the same license (GPL-3.0):

  | This project | Smithbox source |
  |---|---|
  | `nrrelic/regulation.py` | `SoulsFormats/Util/SFUtil.cs` (Nightreign regulation AES), `Formats/DCX.cs`, `Binder/BND4/*.cs`, `Binder/Binder.cs`, `Binder/BinderFileHeader.cs` |
  | `nrrelic/param.py` | `Andre.Formats/Param.cs` (PARAM reader) and the NR paramdef `AttachEffectTableParam.xml` |
  | `nrrelic/live.py` | `Smithbox.Program/Editors/Param Editor/Tools/Memory/ParamReloader.cs`, `SoulsMemoryHandler.cs`, and the offsets in `Smithbox.Data/Assets/PARAM/NR/Param Reloader/1_3_3_0.json` |

- Facts about the game's data layout and the field semantics described in `docs/` were taken from Smithbox's
  NR paramdefs and *Param Annotations*.

---

## 2. Data redistributed in this repository

The files in `data/raw/` (and the derived `data/*.json`, `data/*.csv`, `docs/relic-list.md`) are game data
extracted by the projects below. See [`data/raw/SOURCES.md`](data/raw/SOURCES.md) for exact commits.

| Files | Source | License |
|---|---|---|
| `data/raw/Param/*.csv`, `data/raw/Text/en_US/*`, `data/raw/Text/zh_CN/*` | [BlueWhiteCloud/nightreign-relic-build-tool](https://github.com/BlueWhiteCloud/nightreign-relic-build-tool) | MIT |
| `data/raw/Text/zh_TW/*` | [alfizari/Elden-Ring-Nightreign-Save-Editor](https://github.com/alfizari/Elden-Ring-Nightreign-Save-Editor) | MIT |

The relic ID ranges used for legality checks (`nrrelic/tables.py`, `docs/`) follow `src/globals.py` of
alfizari/Elden-Ring-Nightreign-Save-Editor (MIT).

### MIT License — BlueWhiteCloud/nightreign-relic-build-tool

```
MIT License

Copyright (c) 2026 BlueWhiteCloud

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### MIT License — alfizari/Elden-Ring-Nightreign-Save-Editor

```
MIT License

Copyright (c) 2024 Ahmed

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 3. References consulted (no code copied)

These projects and sites were read to research and cross-check the relic rules documented in `docs/`.
No code from them is included in this repository.

| Project | License |
|---|---|
| [sganggs/nightreign-relic-checker](https://github.com/sganggs/nightreign-relic-checker) | GPL-3.0 |
| [dremary/Night-vassal](https://github.com/dremary/Night-vassal) | AGPL-3.0 |
| [goblock2021/RelicPicker](https://github.com/goblock2021/RelicPicker) | MIT |
| [yk23311/Nightreign-Relic-Editor](https://github.com/yk23311/Nightreign-Relic-Editor) | GPL-3.0 |
| [Doublemoses/NightreignRelicValidator](https://github.com/Doublemoses/NightreignRelicValidator) | (no license) |
| [imcczz779900/nightreign-relic-mcp](https://github.com/imcczz779900/nightreign-relic-mcp) | — |
| [my-missy.com/nightreign-relics](https://my-missy.com/nightreign-relics) | website |
| [eldenring.wiki.gg](https://eldenring.wiki.gg/wiki/Nightreign:Relics), [BWIKI](https://wiki.biligame.com/nightreign/) | community wikis |

---

## 4. Software bundled in the Windows release package

The portable Windows package (`NightreignRelicGacha-win64.zip`, built by `tools/build_windows.py`) bundles
the following unmodified third-party software. License information is included in the package:
`python/LICENSE.txt` (CPython), `python/Lib/site-packages/*.dist-info/` (license files, and SPDX SBOMs for
PySide6/shiboken6), and the full GPL-3.0 / LGPL-3.0 texts in `LICENSES/`.

| Component | License | Source |
|---|---|---|
| CPython 3.13 (embeddable distribution) | PSF-2.0 | <https://www.python.org/> |
| PySide6-Essentials / Qt 6 | **LGPL-3.0-only** OR GPL-2.0-only OR GPL-3.0-only (used under LGPL-3.0) | <https://code.qt.io/cgit/pyside/pyside-setup.git/> |
| shiboken6 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only (used under LGPL-3.0) | <https://code.qt.io/cgit/pyside/pyside-setup.git/> |
| cryptography | Apache-2.0 OR BSD-3-Clause | <https://github.com/pyca/cryptography> |
| cffi | MIT-0 | <https://github.com/python-cffi/cffi> |
| pycparser | BSD-3-Clause | <https://github.com/eliben/pycparser> |
| zstandard (python-zstandard) | BSD-3-Clause | <https://github.com/indygreg/python-zstandard> |
| Microsoft Visual C++ runtime DLLs (shipped inside the PySide6/shiboken6 wheels) | Microsoft redistributable | — |

**About the LGPL-3.0 components (Qt / PySide6 / shiboken6):** they are shipped as separate, unmodified,
dynamically loaded libraries in `python/Lib/site-packages/PySide6` and `shiboken6`. You may replace them with
your own (modified) build of the same version. Their complete source code is available from the Qt project at
the link above; the exact versions used are recorded in the `*.dist-info/METADATA` files inside the package.
Some unused Qt modules (QML/Quick, Designer, OpenGL, tools) are omitted from the package; nothing is modified.

---

### Single-file `.exe` release

`NightreignRelicGacha-*-win64.exe` (built by PyInstaller from `tools/relic_gacha.spec`) bundles the same
components plus the PyInstaller bootloader (GPL-2.0 with a linking exception that permits this use).
The Qt / PySide6 / shiboken6 libraries are stored unmodified inside the executable and unpacked to a temporary
folder at run time. To use a modified version of these LGPL-3.0 libraries, rebuild the executable from this
repository's complete source code and build script against your own PySide6 build (see `README.md` →
*Development*), or use the portable zip release, where they are separate replaceable files. The full license
texts are embedded in the executable (`LICENSE`, `LICENSES/`, `THIRD_PARTY_NOTICES.md`) and are also in this
repository.

---

## 5. Game content

ELDEN RING NIGHTREIGN, its names, text, game data and assets are © FromSoftware, Inc. and © Bandai Namco
Entertainment Inc. Effect and relic names in `data/` and `docs/` are game text quoted for interoperability and
reference. They are **not** covered by this project's license. This is an unofficial fan project and is not
affiliated with or endorsed by FromSoftware or Bandai Namco.
