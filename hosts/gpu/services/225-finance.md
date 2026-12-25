# Finance deployment

The [Finance repository](http://192.168.2.223:3000/syllasrangel/finance) versions the Gitea Actions workflow in `.gitea/workflows/finance.yml` and the runtime in `compose.production.yml`. CI runs on PRs and on `main`. On `main`, passing CI triggers the release over a restricted SSH command.

CT 225 runs Caddy, the Fastify API, and PostgreSQL 17 in Docker Compose. Caddy serves the PWA and proxies `/api/*` on port 8080. PostgreSQL uses the persistent `finance_pgdata` Docker volume. The API applies database migrations on startup.

The Pangolin hostname for Finance is `https://fin.syllas.xyz`. Set the public resource target to `http://192.168.2.225:8080` through the homelab site. Use the same HTTPS origin for the browser and the app server URL.

The release command fetches `main` through a read-only Git deploy key, verifies the requested commit, and builds images tagged with its SHA. Before replacing a running release it saves a PostgreSQL dump under `/srv/finance/backups`. The current release SHA lives at `/srv/finance/current`. A failed startup attempts to restart the preceding release. A database migration can require restoring the dump separately.

The runtime credentials are in `/etc/finance/production.env`, accessible to root on CT 225. The SSH trigger account accepts the runner key from CT 226 and accepts only a commit SHA as its command.

## Shared runner

CT 226 runs `gitea-runner.service` as the unprivileged `gitea-runner` user with Node 22.13.1. The runner is registered to `syllasrangel` and accepts one job at a time. A trusted repository owned by that account can use it by enabling Gitea Actions and selecting `runs-on: homelab-node22`. Jobs execute directly in CT 226 under the runner user, so share it only across repositories whose workflow authors you trust.

Inspect the runner and the running application from the Proxmox node.

```sh
pct exec 226 -- systemctl status gitea-runner
pct exec 226 -- journalctl -u gitea-runner -n 50
pct exec 225 -- docker ps
curl -fsS http://192.168.2.225:8080/healthz
curl -fsS http://192.168.2.225:8080/api/v1/health
```
