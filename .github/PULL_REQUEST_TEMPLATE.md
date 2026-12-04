## Summary / 摘要

<!-- What does this change and why? / 修改內容與原因 -->

## Checklist

- [ ] Tests pass: `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -t .`
- [ ] `python -m pyflakes nrrelic tools tests` is clean
- [ ] Docs updated (rules state their source; unverified parts marked 【推論】)
- [ ] Regenerated `data/` / `docs/relic-list.md` if the raw data or build scripts changed
- [ ] New files carry `SPDX-License-Identifier: GPL-3.0-only`; no code copied from incompatible licenses
- [ ] No game files (regulation.bin, saves) included
