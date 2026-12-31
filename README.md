# Proxmox homelab

Inventory, configuration snapshots, and recovery notes for the Proxmox instances in this homelab.

## Hosts

| Host | Management | Role | Inventory |
| --- | --- | --- | --- |
| `gpu` | `192.168.2.220` | Local AI inference, workspace, Git hosting, and Finance | [Host and guests](hosts/gpu/README.md) |

Use the host name and guest ID together in operational notes, for example `gpu / CT 223`.

Prefer unprivileged LXC containers for new services, including Docker Compose workloads. Use a VM when a workload requires one and record the reason in the service notes.

## Start here

- [Echo Dot and Home Assistant voice control](hosts/home-assistant/echo-dot.md)
- [Boot and health checks](runbooks/boot-and-health.md)
- [Switch between Qwen4 and Muse Glimmer](runbooks/gpu-models.md)
- [Update Strata on CT 221](runbooks/strata-update.md)
- [Model regression tests and reference results](benchmarks/README.md)
- [Backup, restore, and upgrades](runbooks/backup-and-restore.md)
- [Add another Proxmox instance](templates/README.md)
- [Configuration snapshots and exclusions](hosts/gpu/snapshots/README.md)

Keep host-specific facts under `hosts/<host-slug>/` and reusable procedures under `runbooks/`. Update the host page when a service, endpoint, or dependency changes. Record the date of the verification.

The repository includes private LAN addresses and service topology. Use a private Git remote. Keep credentials, live databases, user uploads, host identities, and backup archives in restricted storage outside Git. Store the recovery copy of this repository and the backup archives off the documented host.
