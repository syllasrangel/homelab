# GPU host configuration snapshots

These snapshots document host-specific configuration for inspection and reconstruction.

| Directory | Contents |
| --- | --- |
| [proxmox](proxmox/) | Selected guest configuration fields and Finance release scripts. |
| [systemd](systemd/) | Service units and separate drop-ins. Files named `<unit>.<drop-in>.conf` belong under `/etc/systemd/system/<unit>.service.d/<drop-in>.conf` on the appropriate guest. |
| [gitea-runner](gitea-runner/) | Runner labels and capacity for CT 226. |
| [voice](voice/) | Docker Compose configuration for CT 227. |
| [open-webui](open-webui/) | Allowlisted settings and the local terminal patch. Use `settings.json` as a reference. |

## File placement

- **CT 221** uses `strata-lan.service` for Qwen4, which starts at boot, and [glimmer-strata.service](../scripts/glimmer-strata.service) for the original Glimmer profile. The Glimmer unit and the [Uncensored unit](../scripts/glimmer-uncensored-strata.service) run on demand. See the [model switching runbook](../../../runbooks/gpu-models.md).
- **CT 222:** `open-webui.service`, `open-terminal.service`, drop-in `20-workspace-terminal-instructions.conf`, and `searxng.service`.
- **CT 223:** `gitea.service` and protected configuration in `/etc/gitea/app.ini`.
- **CT 225:** `finance-release` and `finance-trigger` in `/usr/local/sbin/`.
- **CT 226:** `gitea-runner.service` and `/etc/gitea-runner/config.yaml`.
- **CT 227:** Place [compose.yaml](voice/compose.yaml) and [piper-handler.py](voice/piper-handler.py) in `/opt/voice/`. See the [voice service notes](../services/227-voice.md).

## Exclusions

This snapshot excludes API keys, secret-bearing environment files, live databases, proxy credentials, logs, weights, application binaries, and user content. The systemd units refer to credential paths and environment variable names only. Full recovery also needs the protected configuration and data listed in the [backup runbook](../../../runbooks/backup-and-restore.md).
