# Switch Strata models on the RTX 4070

Run a command on the Mac or as root on the Proxmox node `gpu`. CT 221 serves one model at a time at `http://192.168.2.221:8080/v1`. All three models use the same Bearer credential.

| Command | Model ID | Context | Input |
| --- | --- | ---: | --- |
| `use-qwen` | `qwen4-35b-a3b-gsq-rco-q4_k_s` | 1,048,576 | Text and images |
| `use-glimmer` | `glimmer-gsq-rco-iq3_xxs` | 262,144 | Text and images |
| `use-glimmer-uncensored` | `glimmer-uncensored-iq3_xxs` | 262,144 | Text and images |

The switch affects every client. Wait for the readiness message, then select the active model in your client. The controller rejects overlapping switches and requests to switch during generation. If a switch fails, the controller restores the previously active model. Qwen4 has started at boot since 2026-12-31. It is also the default in Hermes. OpenCode and Open WebUI still select the original Glimmer by default.

## Select the active model

- **OpenCode** uses the `strata` provider. Select the active model by its ID from the table, prefixed with `strata/`. The Mac stores all three entries in `~/.config/opencode/opencode.jsonc`.
- **Hermes** uses `/model` to select a model under `strata`. The catalog in `/home/hermes/.hermes/config.yaml` on CT 224 sets each context limit and references `STRATA_API_KEY`.
- **Open WebUI** uses the model picker. All three entries share the same connection and read permissions on CT 222.

The authenticated `GET /v1/models` lists the loaded model. Use the [Strata status check](boot-and-health.md#authenticated-strata-status) to confirm its context and request count. From the Proxmox shell, inspect the service state and the Glimmer log with these commands.

```sh
pct exec 221 -- systemctl show strata-lan glimmer-strata glimmer-uncensored-strata -p Id -p ActiveState
pct exec 221 -- journalctl -u glimmer-strata -n 25 --no-pager
```

## Glimmer Uncensored

The [AtomicChat IQ3_XXS weights](https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF/blob/main/Muse-Glimmer-1.5-30B-Uncensored-IQ3_XXS.gguf) use the original Glimmer tokenizer and CPU vision projector. The separate `uncensored-256k.json` profile points to these weights and writes to `uncensored-256k.engine.log`. Run `use-glimmer` to return to the default.

The GGUF file has SHA-256 `ea4ebcef8c4090f1680733495f98aff51dd2eb3728f2d6b9b34c7a1b1d3e81d9`.

## Glimmer vision

The Glimmer profile uses the Q8_0 vision projector with `--vision-mode cpu`. OpenCode, Hermes and Open WebUI advertise image support for this model.

For post-update checks, use the [model regression tests](../benchmarks/README.md#strata-on-ct-221).

## Installation and removal

- **Mac** — `/usr/local/bin/switch-gpu` runs the host command through the SSH alias `proxmox-gpu`. All three commands link to the script in the same directory.
- **Proxmox** — all three links in `/usr/local/bin` point to `/usr/local/sbin/switch-gpu`. The switch lock is `/run/lock/modelo-gpu.lock`.
- **CT 221** — `/opt/strata-glimmer/switch.py` controls the services. The [Glimmer unit](../hosts/gpu/scripts/glimmer-strata.service) uses `/opt/strata-glimmer/256k.json`, `env.sh` and the shared `/etc/strata/lan.env`. The [scripts](../hosts/gpu/scripts/) include the controller.

To remove both Glimmer variants, run `use-qwen` and verify readiness. On the host, run `pct exec 221 -- systemctl disable glimmer-strata` and `pct exec 221 -- systemctl enable strata-lan`. Set Qwen4 as the default in each client and remove the Glimmer entries. Remove the switch scripts and links on both computers, both Glimmer units from `/etc/systemd/system` and `/opt/strata-glimmer` on CT 221. Run `pct exec 221 -- systemctl daemon-reload` on the host.
