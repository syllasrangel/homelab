# Backup, restore, and upgrades

Apply this independently per host. Use the guest IDs, storage names, storage capacity, and compatibility requirements in its inventory.

## What to preserve

| Layer | Preserve |
| --- | --- |
| Proxmox host | Guest definitions, bridge/firewall and storage config, device mappings, package/driver versions, and the procedures for rebuilding the NVIDIA driver and re-enrolling MOK if necessary |
| LXC 221 | Strata unit, drop-ins and `/usr/local/libexec/strata-init-vram.py`, protected API environment, launcher, prepared model packs and GGUF files, or verified sources plus checksums to re-fetch them |
| LXC 222 | Consistent backup of `/var/lib/open-webui` including SQLite and uploaded/generated files, `/srv/workspace`, protected `/etc/workspace/` settings, units, and the local Open WebUI patch |
| LXC 223 | Gateway and workers, units, protected gateway and Strata keys, media outputs worth keeping, model files or verified sources, and the exact installed backends |
| LXC 224 | Hermes state in `/home/hermes/.hermes`, the SSH configuration and identities, and the [Hermes installation details](../hosts/gpu/services/224-hermes.md) |
| External services | Pangolin configuration and credentials wherever it is hosted, plus any client configuration required for OpenCode |

Use encrypted, access-controlled storage for application data and secrets. Keep a second copy off the Proxmox host. A snapshot of a running SQLite database requires a consistent backup method. Use the Proxmox guest backup mechanism with an appropriate consistency plan, or use SQLite's backup API for a database-only copy. Copying a live `webui.db` alone can omit changes still in the WAL.

## Recovery sequence

1. Identify the target host and confirm the backup time point. Restore to a spare VMID and isolated network when testing, so existing LAN addresses and users stay undisturbed.
2. Restore or rebuild the host bridge, storage, and networking. On a replacement GPU host, validate the NVIDIA driver and NVIDIA UVM nodes before restoring device passthrough. If Secure Boot needs MOK enrollment, do it through the boot console.
3. Restore guest backups or rebuild the guests. Verify local storage names, VMIDs, IPs, and `/dev` mappings before enabling connections. Files included in [the Git snapshots](../hosts/gpu/snapshots/README.md) help review the restored installation.
4. Restore the protected environment and credential files with their intended owner and permissions. Verify that Strata's server key matches the key held by Open WebUI, the media gateway, Hermes, and any OpenCode clients. Verify separately that the WebUI media connection and TTS use the gateway key.
5. Start Strata and check the authenticated status. Start the media services and the workspace. Restore Pangolin routing after the LAN workflow passes.
6. Verify chat, a vision request, web search, a terminal command, a chat-file download, a FLUX render, a music track, a WAV narration, and read-aloud playback. Check the VRAM reserve and expert slots after rendering.

Runbooks and source snapshots are reference material. Use the protected backup for host identities, keys, application settings, and chat data.

## Upgrade notes

- **Proxmox or kernel.** Verify DKMS for the new kernel and ensure boot-console access if a signing key has changed. Check both device-consuming LXCs after the reboot.
- **Strata.** Record the prior CLI and engine versions and the launch configuration. After upgrade, verify context length, vision, output metadata, and the media VRAM lease/restore sequence. Preserve the existing model pack until the new engine is validated.
- **Open WebUI or Open Terminal.** Back up state and inspect the new native `manage_terminal` schema. If `submit` is absent, review the [patch](../hosts/gpu/snapshots/open-webui/manage-terminal-submit.patch) against the new package. Test on a spare environment before applying it. For the captured version the patch paths are relative to the Python `site-packages` directory. Back up the package file, check with `patch --dry-run -p1`, then validate a fresh chat and terminal after loading the change. Recheck tool assignments and permissions after migrations.
- **Media.** Keep the worker commits, model revisions, and CUDA compatibility recorded. Change one renderer at a time, validate a representative job, and confirm the shared lock and reserve restoration. The CT 223 root disk was tight when captured. Verify available space before downloading replacement weights or a second runtime.
- **Secrets.** Restore or rotate the needed credential and update the callers as one coordinated change. Keep secrets in the password manager or backup store. Avoid copying `*.env`, the WebUI database, or API key files to Git.
