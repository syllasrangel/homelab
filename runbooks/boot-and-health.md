# Boot and health checks

Use the host inventory for addresses, VMIDs, and service names. The worked example below is [host `gpu`](../hosts/gpu/README.md).

## Access a container without its password

Sign in to the [Proxmox web interface](https://192.168.2.220:8006) with an account that can open the host shell. In the sidebar, select the **`gpu` node** and open **Shell**. From the host shell, run one command for the container you need:

```sh
pct enter 221   # Strata / Qwen
pct enter 222   # Open WebUI / Open Terminal
pct enter 223   # FLUX / ACE-Step / Chatterbox
pct enter 224   # Hermes Agent
```

`pct enter` opens a shell in a running LXC using your administrative access to the host. A separate LXC password or SSH key is unnecessary. Type `exit` to return to the host shell. Run `pct list` first if you need to check which containers are running.

If the Proxmox login is also unavailable, use an existing authorized administrator session or the host's physical or remote console to recover access. A new SSH key can connect only after its public key is authorized for the target account on the host. For chat access, [Open WebUI](http://192.168.2.222:8080) uses its own account.

## After a host reboot

1. In the Proxmox UI or host shell, confirm that the node, bridge, and backing storage are available.
2. Run `nvidia-smi` on the host. If it fails, check the host NVIDIA driver, DKMS build for the running kernel, Secure Boot, and MOK enrollment before changing an LXC.
3. Check that the expected LXCs have started with `pct list`. On `gpu`, CTs 221 through 224 have `onboot: 1`. If starting the services manually, bring up Strata first, then the media gateway, then Open WebUI and its local dependencies. Hermes CLI sessions depend on Strata.
4. Verify each layer individually, then exercise the user-facing workflow.

```sh
pct status 221
pct status 222
pct status 223
pct status 224
pct exec 221 -- systemctl is-active strata-lan
pct exec 222 -- systemctl is-active open-webui open-terminal searxng
pct exec 223 -- systemctl is-active flux flux-gateway
pct exec 222 -- curl -fsS http://192.168.2.222:8080/health
pct exec 224 -- systemctl is-active ssh
```

CT 221's oneshot service can show `active (exited)` while the inference process is running. Use the API check below to confirm actual readiness.

## NVIDIA driver or Secure Boot

```sh
uname -r
dkms status
mokutil --sb-state
modinfo -F signer nvidia
nvidia-smi
ls -l /dev/nvidia*
pct exec 221 -- nvidia-smi
```

If the driver fails after a kernel upgrade, compare the kernel version with the installed DKMS build and check the kernel journal for signature or module-load errors. If the driver works on the host and fails in a container, inspect the guest's NVIDIA device mappings, access ownership, and corresponding userspace driver libraries. If a replacement DKMS key needs enrollment, schedule physical or remote boot-console access for the MOK Manager confirmation.

## Authenticated Strata status

On `gpu`, the existing CT 223 credential can check the API without exposing the key in command-line arguments or stdout. Run this from the Proxmox host as an administrator:

```sh
pct exec 223 -- python3 - <<'PY'
import json
from pathlib import Path
from urllib.request import Request, urlopen

key = Path("/etc/flux/strata-api-key").read_text().strip()
request = Request(
    "http://192.168.2.221:8080/v1/status",
    headers={"Authorization": f"Bearer {key}"},
)
with urlopen(request, timeout=10) as response:
    status = json.load(response)
vram = status.get("vram") or {}
print(json.dumps({
    "loaded": status.get("loaded"),
    "elastic": vram.get("elastic"),
    "reserve_mib": vram.get("reserve_mib"),
    "expert_slots": vram.get("expert_slots"),
    "expert_slots_full": vram.get("expert_slots_full"),
    "vram_free_mib": vram.get("vram_free_mib"),
    "in_flight": (status.get("activity") or {}).get("in_flight"),
}, indent=2))
PY
```

At idle on `gpu`, expect the Q4 model to be loaded with elastic VRAM enabled, a 512 MiB reserve, and 3,255 expert slots at full capacity. The Strata unit initializes this reservation at startup. During a media lease, expect fewer expert slots and more free VRAM.

## Workspace

Exercise a chat, a search, a harmless command, and a private attachment download. The following health checks do not create a render:

```sh
pct exec 222 -- curl -fsS http://127.0.0.1:8000/health
pct exec 222 -- curl -fsS http://127.0.0.1:8888/
pct exec 222 -- journalctl -b -u open-webui -u open-terminal -u searxng -n 40 --no-pager
```

- If search is active in the admin panel and absent in a chat, inspect the current Qwen model capabilities, default features, and user permissions. The captured default includes `web_search`.
- If a command cannot access an Open WebUI attachment, check **Open WebUI Access** on `workspace-222` and start a fresh terminal. Test that the tunnel variables exist without printing them.
- If a shared shell only echoes commands, check whether the active Open WebUI tool schema still offers `submit`. See [the workspace patch](../hosts/gpu/services/222-workspace.md#local-terminal-patch).

## Media gateway

```sh
pct exec 222 -- curl -fsS http://192.168.2.223:1235/v1/audio/models
pct exec 223 -- journalctl -b -u flux-gateway -n 60 --no-pager
pct exec 223 -- df -h /opt
nvidia-smi
```

From an authorized Open WebUI account, generate a small image, then a short WAV and MP3. Verify that generation finishes with the expected backend in the gateway journal. Verify a separate edit using one reference at 512 × 768. Check Strata status after the GPU job ends. A concurrent GPU request can return 429. If a job returns 503, inspect the reason and wait for an active Strata turn or a pending VRAM restore before retrying.

If the restore remains pending, check `restore.json` exists without editing it, inspect the journal, and verify Strata responds before taking action. Once the gateway is idle and the engine is reachable, a controlled gateway restart runs the documented restoration hook. Deleting the restore record would discard the saved target. Never stop Strata or the gateway mid-job solely because the GPU is busy.
