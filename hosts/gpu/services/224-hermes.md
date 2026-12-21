# CT 224 · Hermes Agent

Deployed and verified on **2026-12-21**. Hermes Agent **v1.0.8** runs on demand as user `hermes` on an unprivileged Debian 13 LXC. The root disk is on `local-lvm`. The CT uses static IPv4 `192.168.2.224/24` on `vmbr0` with gateway `192.168.2.254`.

## Access

From the LAN, use the authorized homelab SSH key. SSH accepts public-key authentication for `hermes` from `192.168.2.0/24`.

```sh
ssh -i ~/.ssh/proxmox_ed25519 hermes@192.168.2.224
hermes
```

The CLI enables the file and terminal toolsets. It runs commands inside CT 224 under the `hermes` account.

## Gateway

`hermes-gateway.service` is an enabled systemd user unit under `hermes`. Linger starts the user manager at CT boot and keeps it running after logout. Check the service with `hermes gateway status`.

The Webapp listens on `http://192.168.2.224:9120` for Pangolin. The login page responds and the configuration API rejects unauthenticated requests. Check the listener with `hermes webapp --status`. If an update leaves the renderer missing, run `hermes webapp --no-open` as `hermes` to rebuild it.

## Inference and state

Hermes uses the custom OpenAI-compatible endpoint at `http://192.168.2.221:8080/v1` with model `qwen4-35b-a3b-gsq-rco-q4_k_s`. The config pins the advertised context at 1,048,576 tokens. Inference capacity is shared with the other [Strata clients](221-strata.md).

| Path | Purpose |
| --- | --- |
| `/home/hermes/.local/bin/hermes` | CLI launcher |
| `/home/hermes/.hermes/config.yaml` | Model and tool settings |
| `/home/hermes/.hermes/.env` | Protected Strata credential, mode `0600` |
| `/home/hermes/.hermes/` | Sessions and agent state |

From the Proxmox node, verify a short chat:

```sh
pct exec 224 -- runuser -l hermes -c 'hermes chat --oneshot --quiet -q "Reply exactly HERMES_OK."'
```

The initial Proxmox backup is in `/var/lib/vz/dump/hermes-private/` on `gpu`, accessible to root. The node has no scheduled backup job or off-node backup storage configured.
