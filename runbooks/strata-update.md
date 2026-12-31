# Update Strata on CT 221

The [GPU container](../hosts/gpu/services/221-strata.md) has two installations. Qwen4 uses root's default installation. Both Glimmer variants share the installation under `/opt/strata-glimmer`. A bare `strata update` in root's shell targets Qwen4.

## Check for updates

From the Mac, open a root shell in CT 221 with `ssh -t proxmox-gpu 'pct enter 221'`. From the Proxmox shell on `gpu`, run `pct enter 221`.

Run the following commands inside CT 221. If the default feed reports an older release than the [release page](https://www.stratat.com/en/releases), use the explicit GitHub feed below. The CLI verifies its signature. The checks can run while the model serves requests.

```bash
feed=https://github.com/Niko1221/Strata/releases/latest/download/strata-feed.json
systemctl is-active strata-lan glimmer-strata glimmer-uncensored-strata
/root/.local/bin/strata update --check --feed "$feed"
(
  cd /opt/strata-glimmer && source ./env.sh &&
    ./bin/strata update --check --feed "$feed"
)
```

The service states appear in the order listed. Record the active unit and check the **Control** and **Engine for** lines for each model. Glimmer can report that the generic engine is absent while its Muse Glimmer engine is installed. If both installations are current, stop here.

## Install and restore the active model

Check [API status](boot-and-health.md#authenticated-strata-status) from the Proxmox host and wait for `in_flight` to reach zero. The shared API is unavailable from the service stop until the model is ready again. Use systemd to restore the original profile and LAN settings.

In the same CT 221 shell, set `unit` to the active service. This example uses the original Glimmer service. For Qwen4, the default at boot, use `strata-lan`, and for Glimmer Uncensored use `glimmer-uncensored-strata`.

```bash
unit=glimmer-strata
systemctl stop "$unit"
```

Once the stop succeeds, run the block for each installation with an available update. The Glimmer subshell keeps its environment local to that block.

**Qwen4**

```bash
/root/.local/bin/strata update --feed "$feed"
/root/.local/bin/strata --version
/root/.local/bin/strata components engines
```

**Both Glimmer variants**

```bash
(
  cd /opt/strata-glimmer && source ./env.sh || exit 1
  ./bin/strata update --feed "$feed"
  ./bin/strata --version
  ./bin/strata components engines
)
```

Review the download and confirm the update. If prompted to start a model, decline and let systemd start the original unit. If the update fails, read the error and check the installed versions before restarting.

```bash
systemctl start "$unit"
systemctl status "$unit" --no-pager
```

If startup fails, inspect `journalctl -u "$unit" -n 50 --no-pager` in CT 221. Run `exit` to return to the Proxmox host and repeat the [authenticated status check](boot-and-health.md#authenticated-strata-status). Confirm that the original model is loaded with the context listed in the [model table](gpu-models.md). Qwen4 can show `active (exited)` while serving.

After every update, run the [fixed Strata test](../benchmarks/README.md#strata-on-ct-221) from the Mac and compare the results with the reference for the loaded model. If the engine changed, also run the long-context test during maintenance.
