# Switch Strata models on the RTX 4070

Run a command on the Mac or as root on the Proxmox node `gpu`. CT 221 serves one model at a time at `http://192.168.2.221:8080/v1`. All three models use the same Bearer credential.

| Command | Model ID | Context | Input |
| --- | --- | ---: | --- |
| `use-qwen` | `qwen4-35b-a3b-gsq-rco-q4_k_s` | 1,048,576 | Text and images |
| `use-glimmer` | `glimmer-gsq-rco-iq3_xxs` | 262,144 | Text and images |
| `use-glimmer-uncensored` | `glimmer-uncensored-iq3_xxs` | 262,144 | Text and images |

The switch affects every client. Wait for the readiness message, then select the active model in your client. The controller rejects overlapping switches and requests to switch during generation. If a switch fails, the controller restores the previously active model. The original Muse Glimmer 1.5 GSQ-RCO starts at boot and is the default in all three clients.

## Select the active model

- **OpenCode** uses the `strata` provider. Select the active model by its ID from the table, prefixed with `strata/`. The Mac stores all three entries in `~/.config/opencode/opencode.jsonc`.
- **Hermes** uses `/model` to select a model under `strata`. The catalog in `/home/hermes/.hermes/config.yaml` on CT 224 sets each context limit and references `STRATA_API_KEY`. The previous configuration is in `/home/hermes/.hermes/backups/before-strata-catalog.yaml`.
- **Open WebUI** uses the model picker. All three entries share the same connection and read permissions on CT 222.

The authenticated `GET /v1/models` lists the loaded model. Use the [Strata status check](boot-and-health.md#authenticated-strata-status) to confirm its context and request count. From the Proxmox shell, inspect the service state and the Glimmer log with these commands.

```sh
pct exec 221 -- systemctl show strata-lan glimmer-strata glimmer-uncensored-strata -p Id -p ActiveState
pct exec 221 -- journalctl -u glimmer-strata -n 25 --no-pager
```

## Glimmer Uncensored

The [AtomicChat IQ3_XXS weights](https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF/blob/main/Muse-Glimmer-1.5-30B-Uncensored-IQ3_XXS.gguf) use the original Glimmer tokenizer and CPU vision projector. The separate `uncensored-256k.json` profile points to these weights and writes to `uncensored-256k.engine.log`. The authenticated API identified a red image on December 28, 2026. Run `use-glimmer` to return to the default.

The GGUF file has SHA-256 `ea4ebcef8c4090f1680733495f98aff51dd2eb3728f2d6b9b34c7a1b1d3e81d9`.

## Glimmer vision

The Glimmer profile uses the Q8_0 vision projector with `--vision-mode cpu`. OpenCode, Hermes and Open WebUI advertise image support for this model. On December 25, 2026, the authenticated API correctly identified all four colors in a 320 × 320 image. The CPU encoded the image in 3.02 seconds and the full request took 6.09 seconds. The engine reported zero GPU operations for image encoding.

## Glimmer performance

The production profile uses [Muse Glimmer 1.5 30B GSQ-RCO IQ3_XXS](https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF) with `--prefill-chunk 512`, suffix prediction enabled and DFlash disabled. On December 24, 2026, this setting increased prefill throughput by **18.9%** over the default and reproduced all four reference answers. DFlash split five layers between the CPU and GPU.

Each profile ran two retrieval prompts of about 4,700 tokens and two runs of the same Python task. Strata 0.2.41 used one session, temperature zero, low reasoning, Q4_1 global KV and FP16 local KV. Rates are medians for each task. The final column compares the visible answer text with the default profile.

| Profile | Prefill (tok/s) | Python decode (tok/s) | Total time | Identical answers |
| --- | ---: | ---: | ---: | ---: |
| Default, 256-token chunks | 1,137.9 | 40.35 | 38.92 s | 4/4 |
| 512-token chunks | 1,353.25 | 40.30 | 37.68 s | 4/4 |
| 128-token chunks | 825.8 | 39.80 | 37.76 s | 2/4 |
| Suffix prediction disabled | 1,133.85 | 38.70 | 32.26 s | 2/4 |
| DFlash-2 | 62.9 | 13.40 | 237.64 s | 2/4 |
| DFlash-2 with `--draft-k 7` | 64.9 | 16.85 | 206.66 s | 2/4 |

The production profile retrieved all five codes in order at 2%, 20%, 50%, 80% and 98% of each prompt. Both runs started with an empty prompt cache.

| Input tokens | Prefill (tok/s) | Decode (tok/s) | Total time | Codes |
| ---: | ---: | ---: | ---: | ---: |
| 60,186 | 1,128.5 | 36.0 | 57.09 s | 5/5 |
| 244,036 | 673.7 | 24.8 | 367.01 s | 5/5 |

## Installation and removal

- **Mac** — `/usr/local/bin/switch-gpu` runs the host command through the SSH alias `proxmox-gpu`. All three commands link to the script in the same directory.
- **Proxmox** — all three links in `/usr/local/bin` point to `/usr/local/sbin/switch-gpu`. The switch lock is `/run/lock/modelo-gpu.lock`.
- **CT 221** — `/opt/strata-glimmer/switch.py` controls the services. The [Glimmer unit](../hosts/gpu/scripts/glimmer-strata.service) uses `/opt/strata-glimmer/256k.json`, `env.sh` and the shared `/etc/strata/lan.env`. The [scripts](../hosts/gpu/scripts/) include the controller and benchmark.

To remove both Glimmer variants, run `use-qwen` and verify readiness. On the host, run `pct exec 221 -- systemctl disable glimmer-strata` and `pct exec 221 -- systemctl enable strata-lan`. Set Qwen4 as the default in each client and remove the Glimmer entries. Remove the switch scripts and links on both computers, both Glimmer units from `/etc/systemd/system` and `/opt/strata-glimmer` on CT 221. Run `pct exec 221 -- systemctl daemon-reload` on the host.
