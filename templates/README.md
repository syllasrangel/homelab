# Add a Proxmox host

1. Choose a stable host slug, such as `storage` or `lab-west`, and create `hosts/<slug>/`.
2. Copy [host.md](host.md) as its `README.md`. Add one row to the root [host index](../README.md).
3. Copy [service.md](service.md) to `hosts/<slug>/services/<vmid>-<service>.md` for each VM or CT. Include the host slug in examples where the VMID alone would be ambiguous.
4. Add a `snapshots/` directory for sanitized configuration if useful. Document what was excluded and where to recover it. Use [the GPU host's snapshot inventory](../hosts/gpu/snapshots/README.md) as a reference.
5. Keep shared procedures in `runbooks/` and link to them from each host. Record differences in the host or service page.

Collect only the host's relevant identity, versions, devices, networks, guest settings, and storage. Omit machine identities, API keys, public proxy tokens, and raw environment files or databases. Date the verification and distinguish a live observation from a historical benchmark.

For a new host, useful first checks are `hostname -s`, `pveversion`, `pct list`, `qm list`, and `pvesm status`. Run read-only checks first and sanitize exported configs before copying them into this repository.
