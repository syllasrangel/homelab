# CT 221 · Strata

Strata Terminal **0.2.36** (Control **0.1.87**) with the NVIDIA engine **0.1.84** serves the ISTA-DASLab **Qwen4-35B-A3B GSQ-RCO-Q4_K_S** model on `http://192.168.2.221:8080/v1`. Its API model ID is `qwen4-35b-a3b-gsq-rco-q4_k_s`. [Model distribution](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF)

| Setting | Active or recorded value |
| --- | --- |
| Context | 1,048,576 tokens, `--parallel 1` |
| Vision | `--vision cpu`; accepts text and image input, returns text |
| Normal VRAM reserve | 512 MiB configured, 3,255 GPU expert slots observed after restoration |
| Elastic VRAM | Enabled via `30-vram-elastic.conf`, whose `ExecStartPost` initializes the reservation |
| Recorded engine tuning | Int8 KV cache, 16,384 resident positions per QSA layer, 4,096-token prompt chunks at normal reserve, MTP up to 3 tokens |
| Service startup | `strata-lan.service` enabled, guest starts with the host |

An `active (exited)` service is expected for this oneshot unit. Confirm the HTTP listener and authenticate to `GET /v1/status` to validate the engine. Check the effective launch flags with `systemctl show strata-lan -p ExecStart`. The [elastic drop-in](../snapshots/systemd/strata-lan.30-vram-elastic.conf) contains the live override.

## Paths

| Path | Purpose |
| --- | --- |
| `/etc/systemd/system/strata-lan.service` and its drop-ins | Service and launch arguments |
| `/etc/strata/lan.env` | Private systemd environment file with `STRATA_API_KEY` |
| `/usr/local/libexec/strata-init-vram.py` | Initializes and publishes the normal VRAM reservation on startup |
| `/root/.local/bin/strata` | Strata CLI |
| `/root/.local/share/strata/Strata-data/models/qwen4-35b-a3b/` | Weights and compatible n-gram data |
| `/root/.local/share/strata/Strata-data/packs/qwen4-35b-a3b-gsq-rco-q4_k_s/` | Prepared engine pack |
| `/root/.local/state/strata/launch/gsq-rco-q4_k_s-1m.engine.log` | Runtime and benchmark log |

For the Mac OpenCode client, the provider ID is `strata/qwen4-35b-a3b-gsq-rco-q4_k_s`. Its config and key live in `~/.config/opencode/opencode.jsonc` and `~/.config/opencode/strata-api-key`. The configured output limit is 8,192 tokens. The local OpenCode file sets `reasoningEffort: "high"` by default, with selectable values `off`, `low`, `high`, and `xhigh`. The Open WebUI default is the same Q4 with empty parameter overrides.

## Recorded benchmarks

The Q4 with CPU vision, INT8 KV cache and MTP processed 1,033,690 prompt tokens at 1,932 tok/s and generated 384 tokens at 78 tok/s. It retrieved a key near the start of the prompt. The earlier Q3 tests below used synthetic input with vision disabled, no reused prompt tokens, and one request. PP is prompt processing and TG is token generation.

| Window | Input tokens | PP tok/s | TG tok/s | Total |
| ---: | ---: | ---: | ---: | ---: |
| 256K | 259,922 | 3,324 | 183 | 1m 19s |
| 512K | 516,962 | 2,708 | 133 | 3m 12s |
| 1M | 1,037,042 | 1,947 | 116 | 8m 54s |

With vision enabled, a text-only LAN test recorded 3,496 PP tok/s and 111 TG tok/s. A separate four-color image test passed in both the API and OpenCode. The 1M setting was verified against the model and engine despite a historical 256K detection warning. [Strata issue](https://github.com/Niko1221/Strata/issues/8373)

The [health runbook](../../../runbooks/boot-and-health.md#authenticated-strata-status) shows how to verify the current reserve using the existing gateway credential.

## NemoChonk evaluation

NemoChonk-Nano-95B-A7B Ultra (`nemochonk-ultra`, CUDA engine 0.1.88) was tested at 128K with BF16 KV, CPU vision, and maximum reasoning. It used 11,665 MiB of GPU memory at startup and the isolated service recorded a 51 GiB memory peak. It retrieved a key from a 69,526-token prompt at 2,255 prompt tok/s and 56 generation tok/s with reasoning and drafting disabled for the throughput measurement.

The evaluation ran with the LAN service stopped temporarily. NemoChonk reported `vram.elastic: false` to the serving API, which prevents the current media gateway from borrowing VRAM. After the evaluation, the Q4 returned to port 8080 with its 512 MiB reserve, and the NemoChonk model and dedicated engine were removed.
