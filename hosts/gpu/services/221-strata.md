# CT 221 · Strata

Strata Terminal **0.2.41** (Control **0.1.93**) serves one model at a time on `http://192.168.2.221:8080/v1`. All three models use the same Bearer key. See the [switching runbook](../../../runbooks/gpu-models.md) for client selection and Glimmer benchmarks.

| Model | Service | Context | Input |
| --- | --- | ---: | --- |
| [Qwen4-35B-A3B GSQ-RCO-Q4_K_S](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) | `strata-lan.service` on demand | 1,048,576 | Text and images |
| [Muse Glimmer 1.5 30B GSQ-RCO IQ3_XXS](https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF) | `glimmer-strata.service` at boot | 262,144 | Text and images |
| [Muse Glimmer 1.5 30B Uncensored IQ3_XXS](https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF) | `glimmer-uncensored-strata.service` on demand | 262,144 | Text and images |

## Qwen4 settings

| Setting | Active or recorded value |
| --- | --- |
| Context | 1,048,576 tokens, `--parallel 1` |
| Vision | `--vision cpu`; accepts text and image input, returns text |
| VRAM reserve | 512 MiB at startup |
| Recorded engine tuning | Int8 KV cache, 16,384 resident positions per QSA layer, 4,096-token prompt chunks at normal reserve, MTP up to 3 tokens |
| Service startup | `use-qwen` starts `strata-lan.service` |

Qwen4 uses a oneshot unit that reports `active (exited)` while serving. Glimmer runs as a foreground service. Use the [authenticated status check](../../../runbooks/boot-and-health.md#authenticated-strata-status) to confirm the loaded model and its context.

## Paths

| Path | Purpose |
| --- | --- |
| `/etc/systemd/system/strata-lan.service` and its drop-ins | Service and launch arguments |
| `/etc/strata/lan.env` | Private systemd environment file with `STRATA_API_KEY` |
| `/root/.local/bin/strata` | Strata CLI |
| `/root/.local/share/strata/Strata-data/models/qwen4-35b-a3b/` | Weights and compatible n-gram data |
| `/root/.local/share/strata/Strata-data/packs/qwen4-35b-a3b-gsq-rco-q4_k_s/` | Prepared engine pack |
| `/root/.local/state/strata/launch/gsq-rco-q4_k_s-1m.engine.log` | Runtime and benchmark log |
| `/opt/strata-glimmer/256k.json` | Glimmer profile with 512-token prefill chunks and DFlash disabled |
| `/opt/strata-glimmer/uncensored-256k.json` and `uncensored-256k.engine.log` | AtomicChat profile and runtime log |
| `/opt/strata-glimmer/256k.engine.log` | Glimmer runtime log |
| `/opt/strata-glimmer/models/mmproj-Muse-Glimmer-1.5-30B-Q8_0.gguf` | Glimmer vision projector on CPU |
| `/opt/strata-glimmer/256k.text-only.json` | Profile backup from before vision was enabled |

OpenCode on the Mac uses `~/.config/opencode/opencode.jsonc` and `~/.config/opencode/strata-api-key`. All three models have an output limit of 8,192 tokens. The default reasoning effort is `high` for Qwen4 and `low` for Glimmer.

## Qwen4 benchmarks

With CPU vision, INT8 KV and MTP, Qwen4 processed 1,033,690 input tokens at 1,932 tok/s and generated 384 tokens at 78 tok/s. It retrieved a key near the start of the prompt. A separate text-only LAN test reached 3,496 tok/s during prefill and 111 tok/s during generation. The four-color image test passed through the API and OpenCode.
