# Security Policy

## Supported versions

Only the latest release receives fixes.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Use GitHub's
[private vulnerability reporting](../../security/advisories/new) instead. Include steps to reproduce and the
affected version. You should receive a response within 7 days.

## Scope

In scope, for example:

- The local web UI (`nrrelic/ui_server.py`) — it binds to `127.0.0.1` only, checks the `Host` header and accepts
  JSON only; bypasses of these protections are in scope.
- File handling that could overwrite or corrupt files outside the paths the user chose (exports, backups).
- Live memory writes that could write outside the verified `AttachEffectTableParam` rows.

Out of scope:

- Anti-cheat detection or bans in ELDEN RING NIGHTREIGN — this tool is for offline use only.
- Issues in third-party components (report them upstream; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
