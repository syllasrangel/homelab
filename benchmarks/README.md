# Model regression tests

Run the relevant test from the repository root on the Mac after each update. Use the same model, profile and workload as the baseline. Record the version, date, results and any settings that changed. Keep the previous baseline until the new release passes.

## Strata on CT 221

Run this check after restoring the service. It uses the active model, verifies the expected context and reads the API key inside the container. It sends a warm-up request, two retrieval prompts and two Python tasks. The GPU serves one request at a time.

```sh
ssh proxmox-gpu 'pct exec 221 -- python3 -' < benchmarks/strata.py
```

Expect four passes. Each retrieval must return the three codes in order. Each Python answer must contain the requested function definition. The script checks the text without executing generated code. Compare median prefill for the retrieval prompts, median decode for the Python tasks and total time for all four requests. Repeat a slow run with the GPU idle before attributing a difference to the update.

For changes to the engine, context or cache, repeat the long workload during maintenance. This can occupy the GPU for several minutes. Use the [model switch commands](../runbooks/gpu-models.md) to select each affected model and restore the original one afterward.

```sh
ssh proxmox-gpu 'pct exec 221 -- python3 - --long' < benchmarks/strata.py
```

Glimmer must return all five codes in order from positions 2%, 20%, 50%, 80% and 98% of the records. Qwen4 must recover the audit key near the start of a roughly one-million-token prompt. Compare the actual input and cached token counts before comparing rates.

## Voice on CT 227

After updating Whisper or Piper, run the following command. The first audio measurement uses five requests for “A luz da sala foi acesa.” with the Faber voice. Whisper receives 24 Portuguese recordings with simulated noise and echo after one warm-up. Scoring ignores punctuation and case.

```sh
ssh proxmox-gpu 'pct exec 227 -- python3 -' < benchmarks/voice.py
```

The reference files `meta.json` and `0.wav` through `23.wav` are in `/var/lib/voice-benchmark/room/` on CT 227. The script checks the audio and reference texts against a fixed SHA-256 digest. Keep these files with the container backup.

## Reference results

Measured December 31, 2026 on the [GPU host](../hosts/gpu/README.md). Strata 0.2.47 uses engine 0.1.99 for both models.

| Model | Workload | Result |
| --- | --- | --- |
| Muse Glimmer GSQ-RCO IQ3_XXS | Four requests, 512-token prefill chunks, suffix prediction, DFlash off | 4/4 passed in both runs, 1,345.2–1,359.15 tokens/s prefill, 40.5–40.6 tokens/s decode, 37.41–37.53 s total |
| Muse Glimmer GSQ-RCO IQ3_XXS | 260,994 input tokens, 138 cached, 120 generated | 5/5 codes in order, 648.5 tokens/s prefill, 23.7 tokens/s decode, 407.70 s |
| Qwen4 GSQ-RCO Q4_K_S | 40,530 records, 1,033,632 input tokens, empty cache, 384 generated | Audit key recovered, 2,371 tokens/s prefill, 81.5 tokens/s decode, 441.01 s |
| Whisper large-v3-turbo | Portuguese, int8, 8 threads, beam 5 | 17/24 exact and 11 word edits out of 347 in both runs. Median 3.347–3.639 s, p90 3.621–3.721 s |
| Piper Faber | First audio chunk, all 24 logical CPUs available | Median 32.0–33.2 ms across two runs |

The earlier Glimmer four-request result on Strata 0.2.41 was 4/4, 1,353.25 tokens/s prefill, 40.30 tokens/s decode and 37.68 s total. Both updated runs used the LAN service with 138 cached tokens per retrieval. The previous run used a separate loopback server.

The earlier long Glimmer run recovered all five codes with 244,036 input tokens and an empty cache. It reached 673.7 tokens/s prefill and 35.6 tokens/s decode. Use the fixed 10,500-record workload above for future comparisons because the prompt lengths differ.

The previous Qwen4 run processed 1,033,690 input tokens at 1,932 tokens/s and generated 384 tokens at 78 tokens/s. Both runs used CPU vision, INT8 KV cache and MTP. The audit test checks the key within the first 120 characters. Generation stops at the 384-token limit.

For isolated profile comparisons, use [benchmark-glimmer.py](benchmark-glimmer.py) on CT 221 with the production service stopped and the Glimmer environment loaded. This separate tool starts its own server on port 18080 and writes results under `/opt/strata-glimmer/context-check/`.
