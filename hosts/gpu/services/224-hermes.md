# CT 224 · Hermes Agent

Deployed and verified on **2026-12-21**. Hermes Agent **v1.0.8** runs on demand as user `hermes` on an unprivileged Debian 13 LXC. The root disk is on `local-lvm`. The CT uses static IPv4 `192.168.2.224/24` on `vmbr0` with gateway `192.168.2.254`.

## Access

From the LAN, use the authorized homelab SSH key. SSH accepts public-key authentication for `hermes` from `192.168.2.0/24`.

```sh
ssh -i ~/.ssh/proxmox_ed25519 hermes@192.168.2.224
hermes
```

The CLI enables the file and terminal toolsets. It runs commands inside CT 224 under the `hermes` account.

The `hermes` account can install Debian's Docker Engine and Compose packages with:

```sh
sudo -n /usr/local/sbin/hermes-install-docker
```

The root-owned [installer](../snapshots/proxmox/hermes-install-docker) takes no arguments. The rule in `/etc/sudoers.d/hermes-docker` authorizes that command alone. Docker Engine 26.1.5 and Compose 2.26.1 are installed. The unprivileged CT has `nesting=1,keyctl=1` and Docker uses `overlay2`. The `hermes` account belongs to the `docker` group, which grants root-equivalent access inside the CT. A `docker run --rm hello-world` test passed both as `hermes` and from its systemd user manager.

## Gateway

`hermes-gateway.service` is an enabled systemd user unit under `hermes`. Linger starts the user manager at CT boot and keeps it running after logout. Check the service with `hermes gateway status`.

The Webapp listens on `http://192.168.2.224:9120` for Pangolin. The login page responds and the configuration API rejects unauthenticated requests. Check the listener with `hermes webapp --status`. If an update leaves the renderer missing, run `hermes webapp --no-open` as `hermes` to rebuild it.

## Inference and state

Hermes connects to `http://192.168.2.221:8080/v1`. The `strata` provider lists Qwen4 (1,048,576 tokens) and both Muse Glimmer variants (262,144 tokens each). The original Muse Glimmer GSQ-RCO is the default. Use `/model` to select the [active model](../../../runbooks/gpu-models.md). All clients share the GPU.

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
