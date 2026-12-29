# Boot and health checks

Use the host inventory for addresses, VMIDs, and service names. The worked example below is [host `gpu`](../hosts/gpu/README.md).

## Access a container without its password

Sign in to the [Proxmox web interface](https://192.168.2.220:8006) with an account that can open the host shell. In the sidebar, select the **`gpu` node** and open **Shell**. From the host shell, run one command for the container you need:

```sh
pct enter 221   # Strata / Qwen4 and Glimmer
pct enter 222   # Open WebUI / Open Terminal
pct enter 223   # Gitea
pct enter 224   # Hermes Agent
pct enter 227   # Voice
```

`pct enter` opens a shell in a running LXC using your administrative access to the host. A separate LXC password or SSH key is unnecessary. Type `exit` to return to the host shell. Run `pct list` first if you need to check which containers are running.

If the Proxmox login is also unavailable, use an existing authorized administrator session or the host's physical or remote console to recover access. A new SSH key can connect only after its public key is authorized for the target account on the host. For chat access, [Open WebUI](http://192.168.2.222:8080) uses its own account.

## After a host reboot

1. In the Proxmox UI or host shell, confirm that the node, bridge, and backing storage are available.
2. Run `nvidia-smi` on the host. If it fails, check the host NVIDIA driver, DKMS build for the running kernel, Secure Boot, and MOK enrollment before changing an LXC.
3. Check the LXCs with `pct list`. On `gpu`, CTs 221 through 227 have `onboot: 1`. If starting the services manually, bring up Strata before Open WebUI and Hermes. Gitea and [voice](../hosts/gpu/services/227-voice.md) start independently.
4. Verify each layer individually, then exercise the user-facing workflow.

```sh
pct status 221
pct status 222
pct status 223
pct status 224
pct status 227
pct exec 227 -- docker compose -f /opt/voice/compose.yaml ps
curl -fsS http://192.168.2.227:8555/readyz
pct exec 221 -- systemctl is-active glimmer-strata
pct exec 222 -- systemctl is-active open-webui open-terminal searxng
pct exec 223 -- systemctl is-active gitea
pct exec 222 -- curl -fsS http://192.168.2.222:8080/health
pct exec 224 -- systemctl is-active ssh
```

Qwen4's oneshot service can show `active (exited)` while the inference process is running. Use the API check below to confirm actual readiness.

## NVIDIA driver or Secure Boot

```sh
uname -r
dkms status
mokutil --sb-state
modinfo -F signer nvidia
nvidia-smi
ls -l /dev/nvidia*
pct exec 221 -- /usr/local/bin/nvidia-smi
```

If the driver fails after a kernel upgrade, compare the kernel version with the installed DKMS build and check the kernel journal for signature or module-load errors. If the driver works on the host and fails in a container, inspect the guest's NVIDIA device mappings, access ownership, and corresponding userspace driver libraries. If a replacement DKMS key needs enrollment, schedule physical or remote boot-console access for the MOK Manager confirmation.

## Authenticated Strata status

On `gpu`, run this from the Proxmox host as an administrator. The check reads the key inside CT 221 and prints model status only.

```sh
pct exec 221 -- python3 - <<'PY'
import json
from pathlib import Path
from urllib.request import Request, urlopen

key = next(
    line.split("=", 1)[1].strip().strip("\"'")
    for line in Path("/etc/strata/lan.env").read_text().splitlines()
    if line.startswith("STRATA_API_KEY=")
)
request = Request(
    "http://192.168.2.221:8080/v1/status",
    headers={"Authorization": f"Bearer {key}"},
)
with urlopen(request, timeout=10) as response:
    status = json.load(response)
print(json.dumps({
    "loaded": status.get("loaded"),
    "model": status.get("model"),
    "vision": status.get("vision"),
    "context": (status.get("context") or {}).get("max_positions"),
    "in_flight": (status.get("activity") or {}).get("in_flight"),
}, indent=2))
PY
```

After boot or `use-glimmer`, expect `glimmer-gsq-rco-iq3_xxs` with 262,144 positions. After `use-glimmer-uncensored`, expect `glimmer-uncensored-iq3_xxs` with 262,144 positions. After `use-qwen`, expect Qwen4 with 1,048,576 positions. See [model switching](gpu-models.md).

## Workspace

Exercise a chat, a search, a harmless command, and a private attachment download. Check the workspace services from the host.

```sh
pct exec 222 -- curl -fsS http://127.0.0.1:8000/health
pct exec 222 -- curl -fsS http://127.0.0.1:8888/
pct exec 222 -- journalctl -b -u open-webui -u open-terminal -u searxng -n 40 --no-pager
```

- If search is active in the admin panel and absent in a chat, inspect the selected model's capabilities, default features, and user permissions. The captured default includes `web_search`.
- If a command cannot access an Open WebUI attachment, check **Open WebUI Access** on `workspace-222` and start a fresh terminal. Test that the tunnel variables exist without printing them.
- If a shared shell only echoes commands, check whether the active Open WebUI tool schema still offers `submit`. See [the workspace patch](../hosts/gpu/services/222-workspace.md#local-terminal-patch).

## Gitea

```sh
pct exec 223 -- systemctl is-active gitea
curl -fsS -o /dev/null http://192.168.2.223:3000/user/login
pct exec 223 -- journalctl -b -u gitea -n 40 --no-pager
```

For a repository with an authorized key, use `git ls-remote` against its SSH URL on port 2222.
