# Contributing

Thanks for helping improve Nightreign Relic Gacha! 歡迎參與貢獻，Issue 與 PR 可用英文或中文撰寫。

## Ways to contribute

- **Report a bug** — use the *Bug report* issue form. Include the launcher you used, the message shown in the
  app (or `logs\error.log` next to the exe / `app\logs\error.log` in the portable folder) and your game
  version.
- **Correct a relic rule or data** — use the *Relic rule / data correction* form. Please include evidence
  (param values, a save-verified example, or a link to the source).
- **Suggest a feature** — use the *Feature request* form.
- **Send a pull request** — see below.

## Development setup

```sh
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt        # Windows: .venv\Scripts\pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -t .
.venv/bin/python -m pyflakes nrrelic tools tests
```

No game files are needed: tests use a synthetic `regulation.bin` built from `data/raw`, a fake process memory
and fake Steam/save folders.

## Pull request guidelines

1. Keep changes focused; one topic per PR.
2. Add or update tests for behaviour changes (`tests/`). All tests and `pyflakes` must pass.
3. Logic belongs in `nrrelic/` (shared by both UIs via `service.py`); keep `qt_app.py` / `ui/` presentation-only.
4. Anything that writes game files or memory must stay safe by default: verify before writing, never leave an
   empty roll table, back up first.
5. Rule documentation (`docs/`) must state its source and mark unverified statements as **【推論】**.
6. Regenerated data: run `tools/build_data.py` and `tools/build_list_md.py` and commit the results together.
7. Every source file starts with `SPDX-License-Identifier: GPL-3.0-only`. By contributing you agree that your
   contribution is licensed under GPL-3.0-only.

## What not to submit

- Game files (`regulation.bin`, saves, extracted assets other than the documented text/param dumps).
- Code copied from projects with incompatible licenses (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
- Features meant for online cheating or anti-cheat evasion.
