# gpu / CT 227 · Voice

Verified on **2026-12-29**. Unprivileged Debian 13.6 LXC with `nesting=1,keyctl=1`, access to all 24 shared logical CPUs, a 12 GiB memory limit and a 24 GiB disk on `local-lvm`. The container starts with Proxmox. Docker Engine 29.10.2 starts the three services using Compose v5.8.1 and `restart: unless-stopped`. Both models run on the CPU.

| Service | LAN endpoint | Configuration |
| --- | --- | --- |
| Wyoming Faster Whisper 3.13.0 | `192.168.2.227:10300` TCP | [Whisper large-v3-turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo), Portuguese, int8, 8 CPU threads, beam 5, voice activity filtering and a prompt of example home commands. |
| Wyoming Piper 2.5.7 | `192.168.2.227:10200` TCP | Piper 1.9.2, `pt_BR-faber-medium` |
| Wyoming-OpenAI-Gateway 0.2.1 | `http://192.168.2.227:8555/v1` | HTTP transcription and speech synthesis through Wyoming |

The services accept unauthenticated traffic on the trusted LAN. The gateway exposes `/v1/audio/transcriptions`, `/v1/audio/speech` and `/v1/voices`. Its `/v1/models` route returned HTTP 404. Set the transcription model manually.

## Clients

In Home Assistant, add **Wyoming Protocol** twice, once for each TCP port above. Select Faster Whisper and Piper in the Assist pipeline. Both endpoints were tested from the Mac. The Assist pipeline was tested by voice through the Echo Dot on 2026-12-30. See [Home Assistant voice control](../../home-assistant/voice.md).

In TypeWhisper, select **OpenAI Compatible**, enter the gateway base URL, set the model to `whisper-1` and choose Portuguese. Use `local` if the app requires an API key. The Mac used for verification runs macOS 12.7.6. TypeWhisper requires [macOS 14 or later](https://github.com/TypeWhisper/typewhisper-mac/blob/main/docs/support-matrix.md), so the desktop app remains untested.

## Health checks and updates

From the LAN, check `curl -fsS http://192.168.2.227:8555/readyz` for `{"status":"ready"}`. The temporary container used almost 7 GiB for Whisper after a test, so the final container has a 12 GiB limit.

### Transcription latency

On 2026-12-28, eight identical Piper recordings of Portuguese commands lasting 1.61–3.08 seconds were sent over Wyoming from CT 227 after one warm-up request. Times cover audio submission through receipt of the transcript. The tests exclude microphone capture, Assist intent handling, device actions and reply synthesis.

| Backend | Median | Slowest | Result |
| --- | ---: | ---: | --- |
| Faster Whisper medium, CPU float32, beam 5 | 4.936 s | 5.316 s | All eight commands preserved |
| Faster Whisper medium, int8, beam 1, 6 threads | 3.106 s | 3.169 s | All eight commands preserved |
| Faster Whisper small, int8, beam 1, 6 threads | 1.141 s | 1.162 s | Three commands had word errors |
| Automatic selection, Fluid Speech Pro int8 | 0.085 s | 0.129 s | All eight commands preserved |

### Portuguese recognition and speech onset

On 2026-12-29, the comparison used 18 phrases spoken by three Piper voices, with added noise for one voice. The 54 recordings contained 312 reference words. Scoring ignored capitalization and punctuation and normalized selected number formats. The timings cover the local Wyoming request after one warm-up.

| Backend | Exact phrases | Word edits | Median | 90th percentile |
| --- | ---: | ---: | ---: | ---: |
| Fluid Speech Pro, previous configuration | 38/54 | 25 | 224 ms | 458 ms |
| Canary 1B v2 int8, previous configuration | 40/54 | 20 | 186 ms | 248 ms |
| Whisper large-v3-turbo int8, before prompt and filtering | 39/54 | 21 | 1.806 s | 2.017 s |

With Canary, the gateway returned three repetitions of a 3-second command from the Mac in 300–323 ms. A 12.46-second dictation from CT 227 took 1.04 seconds. It recognized “Home Assistant” and rendered “Proxmox” as “Prosmox”.

### Whisper large-v3-turbo trial

The comparison used 24 Brazilian Portuguese recordings lasting 4.44–8.76 seconds from the [Google FLEURS pt_br test split](https://huggingface.co/datasets/google/fleurs), licensed under CC BY 4.0. These are read sentences. A second pass added simulated noise and echo. Scoring ignored punctuation and capitalization. Each set contained 347 reference words.

| Backend | Exact sentences, clean | Word edits, clean | Word edits, simulated room | Median, clean |
| --- | ---: | ---: | ---: | ---: |
| Canary 1B v2 | 18/24 | 11 | 16 | 384 ms |
| Whisper large-v3-turbo | 21/24 | 6 | 11 | 2.155 s |
| Fluid Speech Pro | 18/24 | 9 | 17 | 135 ms |
| [Parakeet tuned for pt-BR](https://huggingface.co/joaorura/parakeet-tdt-0.6b-v3-ptBR-sherpa-onnx-int8) | 15/24 | 19 | 21 | 202 ms |

The deployed Turbo configuration adds vocabulary hints and a silence filter. It recognized both “Home Assistant” and “Proxmox” in all three synthetic voices and the longer dictation. A silent recording returned empty text. Five short requests took 1.79–1.91 seconds over Wyoming and the Mac gateway returned one command in 1.95 seconds. The 12.46-second dictation took 2.16 seconds.

### Command prompt and beam 5

Applied on 2026-12-30 after Assist logs showed misheard names and one transcript that repeated the old vocabulary prompt. The comparison used 12 commands in three Piper voices with simulated echo and noise, 36 recordings and 174 reference words. Most commands were absent from the new prompt. These are synthetic recordings; the Echo Dot microphone remains unmeasured.

| Configuration | Exact phrases | Word edits |
| --- | ---: | ---: |
| Previous vocabulary prompt, beam 1 | 17/36 | 60 |
| Command prompt, beam 1 | 21/36 | 28 |
| Command prompt, beam 5 (deployed) | 21/36 | 29 |

The deployed service had a median of 1.83 seconds and a 90th percentile of 3.12 seconds. Occasional requests near 3 seconds also occurred with beam 1. Pinning to performance cores and shortening the Whisper window to 10 or 15 seconds did not reduce latency. Sixteen threads increased it to 2.60 seconds. Silence and white noise returned empty text. Qwen3-ASR 0.6B answered in about 0.2 seconds but returned whole commands copied from the prompt, so it is unsuitable for device control with this prompt.

Piper returned its first audio in 31–63 ms over the LAN in the same session. The previous Compose file is `/opt/voice/compose.yaml.bak-2026-12-30` in CT 227.

On 2026-12-31, the artist name was removed from the prompt. A request the user reported as “João Gomes” had been transcribed as “Tocar Zé Vaqueiro”, a phrase in the prompt. Prompt bias is the likely cause; synthetic tests did not reproduce that substitution. In 24 noisy synthetic recordings with 93 reference words, the prompt with the artist had 21 word edits and the prompt without it had 24. The previous file is `/opt/voice/compose.yaml.bak-2026-12-31` in CT 227.

To return to Canary, use `command: [--stt-library, onnx-asr, --onnx-quantization, int8, --language, pt]` and remove the Whisper `OMP_NUM_THREADS` setting. Apply the change with `pct exec 227 -- docker compose -f /opt/voice/compose.yaml up -d --wait whisper`.

The previous eight-CPU affinity mask caused ONNX Runtime thread placement errors. Allowing all 24 logical CPUs and recreating the Piper container resolved those errors. Over five LAN requests for “A luz da sala foi acesa”, median time to the first audio chunk fell from 439 ms to 45 ms. The Faber recording itself starts with about 230 ms of quiet audio. The tests exclude the conversation agent and playback device.

### Streaming the first sentence

On 2026-12-31, Piper received a local change so that a streamed sentence is spoken as soon as it is complete. The original version waited for the next sentence, so “Vou tocar…” was held until the reply after the tool call. In a test that reproduced this sequence, the first audio moved from 4.03 seconds to 0.03–0.26 seconds. The Echo Dot also needs **Reply delivery** set to *Early* ([settings](../../home-assistant/voice.md#settings-that-matter)). The user confirmed the result by voice on the Echo Dot; the delay there was not measured.

`/opt/voice/piper-handler.py` replaces `wyoming_piper/handler.py` in the container ([copy](../snapshots/voice/piper-handler.py)). The image is pinned by digest to 2.5.7, so `docker compose pull` does not update Piper. To update it, compare the new version's handler with this file first. To undo the change, remove the handler volume and restore `image: rhasspy/wyoming-piper`, or restore `/opt/voice/compose.yaml.bak-2026-12-31-piper`. Then run `docker compose up -d --wait piper`.

The [Compose file](../snapshots/voice/compose.yaml) matches `/opt/voice/compose.yaml` in the container. Run the following on the Proxmox host as an administrator.

```sh
pct exec 227 -- docker compose -f /opt/voice/compose.yaml ps
pct exec 227 -- docker compose -f /opt/voice/compose.yaml pull
pct exec 227 -- docker compose -f /opt/voice/compose.yaml up -d --wait
```

The named volumes `voice_whisper` and `voice_piper` persist the model downloads under `/data`. See the [LXC definition](../snapshots/proxmox/227.conf).

The former VM 227 was replaced on 2026-12-28. Its verified pre-migration archive is `local:backup/vzdump-qemu-227-2026_12_28-23_46_12.vma.zst`. The old VM used cloud-init snippets `voice-227.yaml` and `voice-227-meta.yaml` under `/var/lib/vz/snippets/`. Restore that archive only under a spare ID on an isolated network.
