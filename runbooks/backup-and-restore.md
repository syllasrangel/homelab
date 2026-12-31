# Backup, restore, and upgrades

Apply this independently per host. Use the guest IDs, storage names, storage capacity, and compatibility requirements in its inventory.

## What to preserve

| Layer | Preserve |
| --- | --- |
| Proxmox host | Guest definitions, bridge/firewall and storage config, device mappings, package/driver versions, and the procedures for rebuilding the NVIDIA driver and re-enrolling MOK if necessary |
| LXC 221 | All three Strata units, protected API environment, Qwen4 launcher and packs, `/opt/strata-glimmer` and model weights or verified download sources and checksums |
| LXC 222 | Consistent backup of `/var/lib/open-webui` including SQLite and uploaded/generated files, `/srv/workspace`, protected `/etc/workspace/` settings, units, and the local Open WebUI patch |
| LXC 223 | Gitea unit, protected `/etc/gitea/app.ini`, and a consistent backup of `/var/lib/gitea` with repositories, SQLite data, attachments and SSH host keys |
| LXC 224 | Hermes state in `/home/hermes/.hermes`, the SSH configuration and identities, and the [Hermes installation details](../hosts/gpu/services/224-hermes.md) |
| LXC 225 | A consistent PostgreSQL dump, the protected `/etc/finance/` files, the release SHA from `/srv/finance/current`, and the SSH server and trigger configuration |
| LXC 226 | The runner unit and label configuration, plus the protected runner registration and deployment identity under `/var/lib/gitea-runner` |
| LXC 227 | [Voice configuration](../hosts/gpu/snapshots/voice/) including the Piper handler, Docker volumes `voice_whisper` and `voice_piper`, and the [benchmark recordings](../benchmarks/README.md#voice-on-ct-227) under `/var/lib/voice-benchmark/room/` |
| External services | Pangolin configuration and credentials wherever it is hosted, plus OpenCode settings and the [model switch commands](gpu-models.md) on the Mac and Proxmox host |

Use encrypted, access-controlled storage for application data and secrets. Keep a second copy off the Proxmox host. A snapshot of a running SQLite database requires a consistent backup method. Use the Proxmox guest backup mechanism with an appropriate consistency plan, or use SQLite's backup API for a database-only copy. Copying a live `webui.db` alone can omit changes still in the WAL.

## Recovery sequence

1. Identify the target host and confirm the backup time point. Restore to a spare VMID and isolated network when testing, so existing LAN addresses and users stay undisturbed.
2. Restore or rebuild the host bridge, storage, and networking. On a replacement GPU host, validate the NVIDIA driver and NVIDIA UVM nodes before restoring device passthrough. If Secure Boot needs MOK enrollment, do it through the boot console.
3. Restore guest backups or rebuild the guests. Verify local storage names, VMIDs, IPs, and `/dev` mappings before enabling connections. Files included in [the Git snapshots](../hosts/gpu/snapshots/README.md) help review the restored installation.
4. Restore the protected environment and credential files with their intended owner and permissions. Verify that Strata's server key matches the key held by Open WebUI, Hermes, and any OpenCode clients.
5. Start Strata and check the authenticated status. Start Gitea and the workspace. Restore Pangolin routing after the LAN workflow passes.
6. Verify chat, vision, web search, a terminal command, and a chat-file download. Verify Gitea sign-in and Git access to a private repository.
7. Verify the [Finance endpoints and runner](../hosts/gpu/services/225-finance.md). Restore the Finance database before allowing new writes, and verify that the runner appears online in the owner account.

Runbooks and source snapshots are reference material. Use the protected backup for host identities, keys, application settings, and chat data.

## Upgrade notes

- **Proxmox or kernel.** Verify DKMS for the new kernel and ensure boot-console access if a signing key has changed. Check the Strata GPU passthrough after the reboot.
- **Strata.** Follow the [Strata update procedure](strata-update.md). Preserve the existing model pack until the new engine is validated. Check vision and output metadata after the upgrade.
- **Open WebUI or Open Terminal.** Back up state and inspect the new native `manage_terminal` schema. If `submit` is absent, review the [patch](../hosts/gpu/snapshots/open-webui/manage-terminal-submit.patch) against the new package. Test on a spare environment before applying it. For the captured version the patch paths are relative to the Python `site-packages` directory. Back up the package file, check with `patch --dry-run -p1`, then validate a fresh chat and terminal after loading the change. Recheck tool assignments and permissions after migrations.
- **Gitea.** Back up the configuration and application data before binary updates. Verify the signed release, migrations, sign-in and Git SSH access.
- **Secrets.** Restore or rotate the needed credential and update the callers as one coordinated change. Keep secrets in the password manager or backup store. Avoid copying `*.env`, the WebUI database, or API key files to Git.
