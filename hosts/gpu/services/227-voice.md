# gpu / CT 227 · Voice

The unprivileged Debian 13.6 container uses `nesting=1,keyctl=1` and starts with Proxmox. Docker Engine 29.10.2 starts the three services using Compose v5.8.1 and `restart: unless-stopped`. Both models run on the CPU.

| Service | LAN endpoint | Configuration |
| --- | --- | --- |
| Wyoming Faster Whisper 3.13.0 | `192.168.2.227:10300` TCP | [Whisper large-v3-turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo), Portuguese, int8, 8 CPU threads, beam 5 and voice activity filtering, without a prompt. |
| Wyoming Piper 2.5.7 | `192.168.2.227:10200` TCP | Piper 1.9.2, `pt_BR-faber-medium` |
| Wyoming-OpenAI-Gateway 0.2.1 | `http://192.168.2.227:8555/v1` | HTTP transcription and speech synthesis through Wyoming |

The services accept unauthenticated traffic on the trusted LAN. The gateway exposes `/v1/audio/transcriptions`, `/v1/audio/speech` and `/v1/voices`. Set the transcription model manually because the gateway lacks `/v1/models`.

## Clients

In Home Assistant, add **Wyoming Protocol** twice, once for each TCP port above. Select Faster Whisper and Piper in the Assist pipeline. See [Home Assistant voice control](../../home-assistant/voice.md).

In TypeWhisper, select **OpenAI Compatible**, enter the gateway base URL, set the model to `whisper-1` and choose Portuguese. Use `local` if the app requires an API key. TypeWhisper requires [macOS 14 or later](https://github.com/TypeWhisper/typewhisper-mac/blob/main/docs/support-matrix.md).

## Speech settings

Whisper runs without `--initial-prompt` since 2026-12-31, because it returned a prompt phrase, “Tocar no Spotify.”, instead of what the user said. In seven noisy synthetic commands, one had word errors with the prompt and four had them without it, including “Pausar” heard as “Posar”. The previous Compose file is `/opt/voice/compose.yaml.bak-2026-12-31-prompt` in CT 227. Add pronunciation hints to the [Glimmer instructions](../../home-assistant/voice.md#glimmer-instructions). Allow Piper to use all 24 logical CPUs to avoid ONNX Runtime thread placement errors.

For post-update checks, use the [model regression tests](../../../benchmarks/README.md#voice-on-ct-227).

## Health checks and updates

From the LAN, check `curl -fsS http://192.168.2.227:8555/readyz` for `{"status":"ready"}`.

### Streaming the first sentence

The local Piper handler speaks each completed sentence as it arrives. Set **Reply delivery** to **Early** on both Echo Dot assistants. [Home Assistant settings](../../home-assistant/voice.md#settings-that-matter)

`/opt/voice/piper-handler.py` replaces `wyoming_piper/handler.py` in the container ([copy](../snapshots/voice/piper-handler.py)). The image is pinned by digest to 2.5.7, so `docker compose pull` does not update Piper. To update it, compare the new version's handler with this file first. To undo the change, remove the handler volume and restore `image: rhasspy/wyoming-piper`, or restore `/opt/voice/compose.yaml.bak-2026-12-31-piper`. Then run `docker compose up -d --wait piper`.

The [Compose file](../snapshots/voice/compose.yaml) belongs at `/opt/voice/compose.yaml`. Run the following on the Proxmox host as an administrator.

```sh
pct exec 227 -- docker compose -f /opt/voice/compose.yaml ps
pct exec 227 -- docker compose -f /opt/voice/compose.yaml pull
pct exec 227 -- docker compose -f /opt/voice/compose.yaml up -d --wait
```

The named volumes `voice_whisper` and `voice_piper` persist the model downloads under `/data`. See the [LXC definition](../snapshots/proxmox/227.conf).

For recovery from the pre-migration VM backup `local:backup/vzdump-qemu-227-2026_12_28-23_46_12.vma.zst`, use a spare ID and an isolated network. Its cloud-init snippets are `voice-227.yaml` and `voice-227-meta.yaml` under `/var/lib/vz/snippets/`.
