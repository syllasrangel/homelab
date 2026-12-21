# CT 223 · Media

The production integration for Open WebUI is `http://192.168.2.223:1235/v1`, served by the enabled `flux-gateway.service`. The separate enabled `flux.service` exposes the CPU FLUX API on port `1234` for direct use. Gateway synthesis requests remain authenticated.

| Purpose | Route | Model or default |
| --- | --- | --- |
| Image generation | `POST /v1/images/generations` | FLUX.3 Image Klein distilled Q5_K_M, 512 × 768 default |
| Image edit | `POST /v1/images/edits` | Same model, one PNG/JPEG/WebP reference, dimensions default to the reference |
| Music | `POST /v1/audio/music` | ACE-Step 1.5 Turbo Q5_K_M, MP3, requested duration 10–600 s |
| Voiceover and playback | `POST /v1/audio/speech` | Chatterbox V3 pt-BR, `locutora-br`, mono WAV or MP3 at 24 kHz |
| Voice discovery | `GET /v1/audio/models`, `GET /v1/audio/voices` | Public model and voice names with synthesis still authenticated |

## Shared RTX policy

The gateway serializes CUDA image generation, edits, music, and voiceover. It checks Strata activity, saves the previous reserve and expert-slot count, and asks Strata for a **6,144 MiB reserve** via `POST /v1/vram`. This is a target, not the available amount. In practice the request has yielded about **3.6 GiB free**. The admission check requires at least **3,300 MiB free**.

The worker releases its CUDA allocations on exit. The gateway records the current reserve and expert slots before lending, and retries restoration if Strata is busy. The saved state is `/var/lib/flux-gateway/restore.json`; the unit has a privileged `ExecStopPost` that also tries restoration. With Q4, the FLUX and ACE-Step smoke tests each reduced the expert cache from **3,255 to 1,295 slots**, with **3,655 MiB free** immediately after lending. Both restored **3,255 slots** and the **512 MiB** reserve. Strata kept the same process through both jobs.

| Status | Meaning |
| --- | --- |
| `401` | Missing or invalid gateway key |
| `422` | An image request is outside the supported CUDA profile |
| `429` | Another job already holds the required lock; media jobs are not queued |
| `503` | VRAM lending is unavailable, restoration is pending, or the CUDA worker failed |

Gateway image and music jobs never fall back to CPU. Chatterbox supports an explicit CPU mode with its own lock. The Open WebUI `gerar_narracao` tool defaults to CUDA and produces WAV. Native read-aloud explicitly uses CPU and produces MP3. CPU voice can run alongside a CUDA media job, subject to host CPU and RAM load.

## FLUX profiles

| Operation | Max side | Max area | Validated examples |
| --- | ---: | ---: | --- |
| Generation | 2,560 px | 3,444,736 px | 1,856 × 1,856, 2,560 × 1,280, 1,280 × 2,560 |
| Editing | 2,048 px | 2,663,424 px per image | 1,632 × 1,632, 2,048 × 1,280 |

Dimensions must be multiples of 16. The edit limit applies to both reference and output, and masks and multiple references are outside the profile. A typical 4,032 × 3,024 phone photo is rejected until resized. The encoder runs on CPU. The VAE runs on CPU up to 1,048,576 pixels, then uses CUDA tiling with 512 px tiles and 12.5% overlap. Diffusion uses CUDA, 16 Euler steps, and CFG 1. The per-worker budget is 2.6 GiB, or 2.7 GiB for the larger tiled VAE profile.

Model paths are `/opt/flux/models/flux3/` for the diffusion weights and Qwen3-VL-4B-Instruct Q4_K_M encoder, and `/opt/flux/models/flux2-vae.safetensors` for the shared VAE. The CUDA build is `/opt/flux/runtime-cuda/build/bin/sd-cli`, source commit `da36a8e`. FLUX.2 generator weights were removed. The historical UHD 770 Vulkan trial produced invalid output and was not selected for serving.

## Audio runtimes

- **ACE-Step.** `acestep.cpp` commit `dea01b4`, under `/opt/ace-step`. The gateway runs separate `ace-lm` and `ace-synth` stages with the 1.7B Q8_0 LM, 0.6B Q8_0 encoder, Turbo Q5_K_M DiT, and BF16 VAE. The WAV/MP3 playback model selection is separate from the music tool. Music returns MP3 and supports instrumental or vocals. The old 60-second CUDA cutoff was removed. Four minutes was validated; the accepted 600-second ceiling is an input limit.
- **Chatterbox.** The dedicated Brazilian Portuguese V3 checkpoint and built-in voice live under `/opt/chatterbox/models`. The runner uses Python 3.12, PyTorch 2.8.0 with CUDA 12.8 wheels, and the official Space loader at `9e51582`. It validates scripts up to 1,800 characters and chunks them around 260. CUDA runs the autoregressive stage in BF16 and preserves original precision for decoding and watermarking. Full-precision CUDA exhausted the available VRAM. CPU voice uses six threads. One voice is configured.

## Recorded validations

These are measured examples, with end-to-end and worker times identified separately.

| Workload | Result |
| --- | --- |
| FLUX generation 512 × 768 with Strata Q4 | 20.9 s via CUDA gateway |
| ACE-Step 15 s with Strata Q4 | 7.4 s via CUDA gateway, 14.64 s MP3 |
| FLUX generation 1,856 × 1,856 | 60.7 s, 3,062 MiB observed |
| FLUX editing 1,632 × 1,632 | 67.8 s, 3,108 MiB observed |
| ACE-Step 240 s of music | 26.7 s via CUDA gateway |
| Chatterbox same short script | CPU 25.2 s for 9.16 s of audio; CUDA 12.9 s end-to-end for 10.12 s |
| Chatterbox via Open WebUI | 15.62 s of audio, 8.45 s inside CUDA worker, 2,716 MiB reserved at peak by PyTorch |
| CUDA voice and image concurrently | Voice completed, overlapping image received 429, Strata restored |

## Paths and credentials

Gateway code lives in `/opt/flux/`, and the Chatterbox worker in `/opt/chatterbox/render_voice.py`. Benchmark outputs are under `/var/lib/flux/output/` and `/var/lib/flux-gateway/chatterbox-benchmark/`. Chat files are stored by Open WebUI in CT 222. Credential files live at `/etc/flux/api-key` and `/etc/flux/strata-api-key` and are loaded with systemd credentials.

[Gateway source snapshot](../snapshots/gateway/) · [Boot and health checks](../../../runbooks/boot-and-health.md#media-gateway) · [Chatterbox checkpoint](https://huggingface.co/ResembleAI/Chatterbox-Multilingual-pt-br)
