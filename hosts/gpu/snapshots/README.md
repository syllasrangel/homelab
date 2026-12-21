# GPU host configuration snapshots

Captured from the running deployment on **2026-12-21**. These files are a reference for inspection and reconstruction. Guest IDs, addresses, environment files, model paths, and executable paths are specific to this host.

| Directory | Contents |
| --- | --- |
| [proxmox](proxmox/) | Allowlisted `pct config` fields for CTs 221–223. Hardware addresses and unrelated host metadata were omitted. |
| [systemd](systemd/) | Service units and separate drop-ins. Files named `<unit>.<drop-in>.conf` belong under `/etc/systemd/system/<unit>.service.d/<drop-in>.conf` on the appropriate guest. |
| [gateway](gateway/) | Current FLUX media gateway, ACE-Step module, Chatterbox module, and Chatterbox worker. |
| [open-webui](open-webui/) | Allowlisted settings, media tool source as registered in SQLite, and the local terminal patch. `settings.json` is a reference snapshot, not an Open WebUI import file. |

## File placement

- **CT 221:** `strata-lan.service` and drop-in `30-vram-elastic.conf`. Install `strata-init-vram.py` at `/usr/local/libexec/strata-init-vram.py`.
- **CT 222:** `open-webui.service`, `open-terminal.service`, drop-in `20-workspace-terminal-instructions.conf`, and `searxng.service`. The two Python tool snapshots are registered Open WebUI tool source, with their assignments listed in `settings.json`.
- **CT 223:** `flux.service` and `flux-gateway.service`. The gateway and its two adapters live under `/opt/flux/`. The `render_voice.py` script lives at `/opt/chatterbox/render_voice.py`.

## Exclusions

This snapshot excludes API keys, secret-bearing environment files, live databases, proxy credentials, logs, weights, application binaries, and user content. The systemd units refer to credential paths and environment variable names only. Full recovery also needs the protected configuration and data listed in the [backup runbook](../../../runbooks/backup-and-restore.md).
