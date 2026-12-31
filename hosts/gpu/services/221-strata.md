# CT 221 · Strata

Strata Terminal **0.2.47** (Control **0.1.99**) serves one model at a time on `http://192.168.2.221:8080/v1`. All three models use the same Bearer key. See the [switching runbook](../../../runbooks/gpu-models.md) for client selection.

The Qwen4 and Muse Glimmer engines both run version **0.1.99**, verified December 31, 2026. See the [update runbook](../../../runbooks/strata-update.md) for both installations.

| Model | Service | Context | Input |
| --- | --- | ---: | --- |
| [Qwen4-35B-A3B GSQ-RCO-Q4_K_S](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) | `strata-lan.service` at boot | 1,048,576 | Text and images |
| [Muse Glimmer 1.5 30B GSQ-RCO IQ3_XXS](https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF) | `glimmer-strata.service` on demand | 262,144 | Text and images |
| [Muse Glimmer 1.5 30B Uncensored IQ3_XXS](https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF) | `glimmer-uncensored-strata.service` on demand | 262,144 | Text and images |

## Qwen4 settings

| Setting | Value |
| --- | --- |
| Context | 1,048,576 tokens, `--parallel 1` |
| Vision | `--vision cpu`; accepts text and image input, returns text |
| VRAM reserve | 512 MiB at startup |
| Engine tuning | Int8 KV cache, 16,384 resident positions per QSA layer, 4,096-token prompt chunks at normal reserve, MTP up to 3 tokens |
| Service startup | `use-qwen` starts `strata-lan.service` |

Qwen4 uses a oneshot unit that reports `active (exited)` while serving. Glimmer runs as a foreground service. Use the [authenticated status check](../../../runbooks/boot-and-health.md#authenticated-strata-status) to confirm the loaded model and its context.

## Paths

| Path | Purpose |
| --- | --- |
| `/etc/systemd/system/strata-lan.service` and its drop-ins | Service and launch arguments |
| `/etc/strata/lan.env` | Private systemd environment file with `STRATA_API_KEY` |
| `/root/.local/bin/strata` | Strata CLI |
| `/opt/strata-glimmer/bin/strata` | Strata CLI for both Glimmer variants, using `/opt/strata-glimmer/env.sh` |
| `/root/.local/share/strata/Strata-data/models/qwen4-35b-a3b/` | Weights and compatible n-gram data |
| `/root/.local/share/strata/Strata-data/packs/qwen4-35b-a3b-gsq-rco-q4_k_s/` | Prepared engine pack |
| `/root/.local/state/strata/launch/gsq-rco-q4_k_s-1m.engine.log` | Runtime log |
| `/opt/strata-glimmer/256k.json` | Glimmer profile with 512-token prefill chunks and DFlash disabled |
| `/opt/strata-glimmer/uncensored-256k.json` and `uncensored-256k.engine.log` | AtomicChat profile and runtime log |
| `/opt/strata-glimmer/256k.engine.log` | Glimmer runtime log |
| `/opt/strata-glimmer/models/mmproj-Muse-Glimmer-1.5-30B-Q8_0.gguf` | Glimmer vision projector on CPU |
| `/opt/strata-glimmer/256k.text-only.json` | Profile backup from before vision was enabled |

OpenCode on the Mac uses `~/.config/opencode/opencode.jsonc` and `~/.config/opencode/strata-api-key`. All three models have an output limit of 8,192 tokens. The default reasoning effort is `high` for Qwen4 and `low` for Glimmer.

For post-update checks, use the [model regression tests](../../../benchmarks/README.md#strata-on-ct-221).
