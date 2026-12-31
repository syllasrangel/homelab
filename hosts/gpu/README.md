# GPU host

The Proxmox node `gpu` runs at `192.168.2.220`. Hardware was verified on **2026-12-21**. The Strata model profiles were verified on **2026-12-24**.

| Component | Configuration |
| --- | --- |
| Platform | Proxmox VE 9.3.1, kernel `7.0.14-35-pve` |
| Hardware | Intel Core i7-13700K, 64 GB DDR5, GeForce RTX 4070 with 12,282 MiB VRAM, 1 TB NVMe |
| LAN | `vmbr0` on `nic0`, `192.168.2.220/24`, gateway `192.168.2.254` |
| Storage | `local` for directory storage and `local-lvm` for guest disks, backed by LVM thin provisioning |
| NVIDIA | Host driver `620.70.10`, DKMS signed, Secure Boot enabled and DKMS signing key enrolled in MOK |
| Host modules | NVIDIA and UVM on the host. `/etc/modules-load.d/strata-nvidia.conf` loads UVM at boot. |

## Guests

Seven unprivileged Debian 13 containers run on `vmbr0`. All start automatically with the node.

| Guest | Address | Service | vCPUs | RAM limit | Disk |
| --- | --- | --- | ---: | ---: | ---: |
| `221` | `192.168.2.221` | [Strata / Qwen4 and Glimmer](services/221-strata.md) | 16 | 54 GiB | 192 GiB |
| `222` | `192.168.2.222` | [Open WebUI, Open Terminal, and SearXNG](services/222-workspace.md) | 4 | 8 GiB | 80 GiB |
| `223` | `192.168.2.223` | [Gitea](services/223-gitea.md) | 2 | 2 GiB | 16 GiB |
| `224` | `192.168.2.224` | [Hermes Agent](services/224-hermes.md) | 2 | 4 GiB | 24 GiB |
| `225` | `192.168.2.225` | [Finance](services/225-finance.md) | 4 | 4 GiB | 28 GiB |
| `226` | `192.168.2.226` | [Shared Gitea Actions runner](services/225-finance.md#shared-runner) | 4 | 4 GiB | 20 GiB |
| `227` | `192.168.2.227` | [Voice, Wyoming Faster Whisper with large-v3-turbo, Piper and Wyoming-OpenAI-Gateway](services/227-voice.md) | 24 | 12 GiB | 24 GiB |

CPU and RAM limits overlap across the guests. Container limits are ceilings. Thin-pool capacity does not automatically increase space inside the guest filesystem.

[Access a container without its password](../../runbooks/boot-and-health.md#access-a-container-without-its-password)

## Service paths

- CT 227 serves Wyoming STT on TCP 10300 and TTS on TCP 10200. The OpenAI-compatible gateway serves HTTP on port 8555. [Client settings and checks](services/227-voice.md) · [Echo Dot in the living room](../home-assistant/echo-dot.md)

- Browsers on the LAN reach Open WebUI at `http://192.168.2.222:8080`. The user's existing Pangolin route fronts the interface. Its public domain and proxy-side configuration were outside the live inventory.
- Open WebUI connects to Strata at `http://192.168.2.221:8080/v1` using Bearer authentication.
- Open Terminal (`127.0.0.1:8000`) and SearXNG (`127.0.0.1:8888`) are local to CT 222. A tunnel created for an authorized Open Terminal process reaches back into Open WebUI as the calling user.
- CT 221 uses the host GPU for one model at a time. [Switch models](../../runbooks/gpu-models.md) from the Mac or the Proxmox shell.
- Gitea is available on the LAN at `http://192.168.2.223:3000`, with Git over SSH on port 2222.
- Hermes runs on demand via SSH on CT 224 and sends model requests to Strata. The agent has no NVIDIA devices assigned.
- Gitea assigns Finance CI jobs to CT 226. After CI passes on `main`, the runner requests deployment on CT 225, where Docker Compose serves the PWA and API at `http://192.168.2.225:8080`.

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
