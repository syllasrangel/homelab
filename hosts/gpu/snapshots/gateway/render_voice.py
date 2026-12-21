#!/usr/bin/env python3
"""Synthesize a pt-BR voiceover with the dedicated Chatterbox V3 checkpoint."""
import argparse
import json
import re
import textwrap
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from chatterbox.src.chatterbox.tts import ChatterboxTTS

ROOT = Path("/opt/chatterbox")
MODELS = ROOT / "models"


def text_chunks(text):
    chunks = []
    current = ""
    for sentence in re.split(r"(?<=[.!?…])\s+|\n+", text.strip()):
        for phrase in textwrap.wrap(sentence, width=260, break_long_words=False, break_on_hyphens=False):
            if current and len(current) + len(phrase) + 1 > 260:
                chunks.append(current)
                current = ""
            current = f"{current} {phrase}".strip()
    if current:
        chunks.append(current)
    return chunks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("cpu", "cuda"), required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    request = json.loads(args.request.read_text())
    seconds_start = time.monotonic()
    torch.set_num_threads(6 if args.device == "cpu" else 2)
    torch.set_num_interop_threads(2)
    seed = request.get("seed", 48)
    torch.manual_seed(seed)
    np.random.seed(seed)
    if args.device == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is unavailable in the Chatterbox runtime")
        torch.cuda.reset_peak_memory_stats()
    with torch.inference_mode():
        model = ChatterboxTTS.from_local(MODELS, "cpu")
        if args.device == "cuda":
            # Cast the autoregressive stage before loading it onto the card.
            # Keep the waveform decoder and the watermark in their original precision.
            model.t3.to(dtype=torch.bfloat16)
            model.to("cuda")
            t3_inference = model.t3.inference

            def infer_t3(*call_args, **call_kwargs):
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    return t3_inference(*call_args, **call_kwargs)

            model.t3.inference = infer_t3
        blocks = []
        for chunk in text_chunks(request["input"]):
            waveform = model.generate(
                chunk, language_id="pt", exaggeration=request["exaggeration"],
                cfg_weight=request["cfg_weight"], temperature=request["temperature"],
            ).squeeze().float().numpy()
            if waveform.ndim != 1 or waveform.size < model.sr // 10 or not np.isfinite(waveform).all():
                raise RuntimeError("Invalid Chatterbox waveform")
            if blocks:
                blocks.append(np.zeros(int(model.sr * 0.18), dtype=np.float32))
            blocks.append(waveform)
    audio = np.concatenate(blocks)
    fmt = request["response_format"]
    if fmt == "wav":
        sf.write(args.output, audio, model.sr, format="WAV", subtype="PCM_16")
    else:
        sf.write(args.output, audio, model.sr, format="MP3")
    peak_mib = round(torch.cuda.max_memory_reserved() / 2**20, 1) if args.device == "cuda" else None
    print(json.dumps({"backend": args.device, "duration": round(audio.size / model.sr, 2),
                      "sample_rate": model.sr, "seconds": round(time.monotonic() - seconds_start, 2),
                      "torch_peak_reserved_mib": peak_mib}))


if __name__ == "__main__":
    main()
