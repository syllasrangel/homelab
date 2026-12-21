# GPU host

Verified live on **2026-12-21**. This page documents the Proxmox node named `gpu` at `192.168.2.220`.

| Component | Configuration |
| --- | --- |
| Platform | Proxmox VE 9.3.1, kernel `7.0.14-35-pve` |
| Hardware | Intel Core i7-13700K, 64 GB DDR5, GeForce RTX 4070 with 12,282 MiB VRAM, 1 TB NVMe |
| LAN | `vmbr0` on `nic0`, `192.168.2.220/24`, gateway `192.168.2.254` |
| Storage | `local` for directory storage and `local-lvm` for guest disks, backed by LVM thin provisioning |
| NVIDIA | Host driver `620.70.10`, DKMS signed, Secure Boot enabled and DKMS signing key enrolled in MOK |
| Host modules | NVIDIA and UVM on the host. `/etc/modules-load.d/strata-nvidia.conf` loads UVM at boot. |

## Guests

All four are amd64, unprivileged Debian 13 containers on `vmbr0`. They start automatically with the node.

| CT | Address | Service | vCPUs | RAM limit | Disk |
| --- | --- | --- | ---: | ---: | ---: |
| `221` | `192.168.2.221` | [Strata / Qwen4](services/221-strata.md) | 16 | 54 GiB | 192 GiB |
| `222` | `192.168.2.222` | [Open WebUI, Open Terminal, and SearXNG](services/222-workspace.md) | 4 | 8 GiB | 80 GiB |
| `223` | `192.168.2.223` | [FLUX, ACE-Step, and Chatterbox](services/223-media.md) | 16 | 12 GiB | 32 GiB |
| `224` | `192.168.2.224` | [Hermes Agent](services/224-hermes.md) | 2 | 4 GiB | 24 GiB |

CPU and RAM limits overlap across the guests. They are ceilings rather than dedicated resources. No swap was configured inside the guests. The CT 223 filesystem had roughly **2.1 GiB available** at verification. Thin-pool capacity does not automatically increase space inside the guest filesystem.

[Access a container without its password](../../runbooks/boot-and-health.md#access-a-container-without-its-password)

## Service paths

- Browsers on the LAN reach Open WebUI at `http://192.168.2.222:8080`. The user's existing Pangolin route fronts the interface. Its public domain and proxy-side configuration were outside the live inventory.
- Open WebUI connects to Strata at `http://192.168.2.221:8080/v1` and the media gateway at `http://192.168.2.223:1235/v1`, both using Bearer authentication.
- Open Terminal (`127.0.0.1:8000`) and SearXNG (`127.0.0.1:8888`) are local to CT 222. A tunnel created for an authorized Open Terminal process reaches back into Open WebUI as the calling user.
- CTs 221 and 223 share the host NVIDIA devices. The media gateway temporarily borrows VRAM from Strata. [Sharing and recovery](services/223-media.md#shared-rtx-policy)
- The FLUX CPU service is available separately on `192.168.2.223:1234`. Open WebUI media jobs use the gateway on port 1235.
- Hermes runs on demand via SSH on CT 224 and sends model requests to Strata. The agent has no NVIDIA devices assigned.

## Discovery

Run on the Proxmox host as an administrator:

```sh
pveversion
pct list
pvesm status
nvidia-smi
dkms status
mokutil --sb-state
```

[Guest configuration snapshots](snapshots/proxmox/) · [Boot and health checks](../../runbooks/boot-and-health.md)
