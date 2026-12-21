"""Run one ACE-Step 1.5 Turbo music request."""
from pathlib import Path
import json
import logging
import re
import subprocess
import tempfile

ROOT = Path("/opt/ace-step")
MODEL_DIR = ROOT / "models"
LOG = logging.getLogger("flux-gateway")


def request_from_json(data):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    caption = data.get("prompt")
    seconds = data.get("duration", 30)
    instrumental = data.get("instrumental", True)
    lyrics = data.get("lyrics", "")
    language = data.get("language", "")
    if not isinstance(caption, str) or not caption.strip() or len(caption) > 1600:
        raise ValueError("Use a music prompt of 1–1600 characters")
    if type(seconds) is not int or not 10 <= seconds <= 600:
        raise ValueError("Duration must be between 10 and 600 seconds")
    if type(instrumental) is not bool or not isinstance(lyrics, str) or len(lyrics) > 2500:
        raise ValueError("Invalid instrumental or lyrics field")
    if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2}|", language):
        raise ValueError("Use a two-letter vocal language code")
    return {
        "caption": caption.strip(), "duration": seconds,
        "lyrics": "[Instrumental]" if instrumental else lyrics.strip(),
        "vocal_language": "" if instrumental else language,
        "task_type": "text2music", "inference_steps": 8, "shift": 3.0,
        "seed": -1, "output_format": "mp3",
        "lm_model": "acestep-5Hz-lm-1.7B-Q8_0.gguf",
        "synth_model": "acestep-v15-turbo-Q5_K_M.gguf",
    }


def _run_stage(command, folder, log, timeout):
    try:
        subprocess.run(command, cwd=folder, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout)
    except subprocess.CalledProcessError:
        log.flush()
        lines = (folder / "worker.log").read_text(errors="replace").splitlines()
        for line in [line for line in lines if re.search(r"FATAL:|GGML_ASSERT|CUDA error|out of memory|failed to allocate|ggml.*aborted", line, re.I)][-4:]:
            LOG.warning("ACE-Step %s: %s", Path(command[0]).name, line[:300])
        raise


def render_music(request, work_dir):
    with tempfile.TemporaryDirectory(prefix="music-", dir=work_dir) as tmp:
        folder = Path(tmp)
        spec = folder / "song.json"
        spec.write_text(json.dumps(request))
        common = ["--models", str(MODEL_DIR), "--device", "CUDA0", "--no-batch-cfg"]
        deadline = 180
        # The 5 Hz LM generates roughly five audio codes per second plus text overhead.
        max_seq = "3072" if request["duration"] <= 360 else "4096"
        with (folder / "worker.log").open("wb") as log:
            _run_stage(
                [str(ROOT / "build/ace-lm"), *common, "--request", str(spec), "--max-seq", max_seq],
                folder, log, deadline,
            )
            _run_stage(
                [str(ROOT / "build/ace-synth"), *common, "--request", str(folder / "song0.json"),
                 "--vae-chunk", "256", "--vae-overlap", "32"],
                folder, log, deadline,
            )
        output = folder / "song00.mp3"
        audio = output.read_bytes()
        if len(audio) < 4096 or not (audio[:3] == b"ID3" or audio[0] == 0xff and audio[1] & 0xe0 == 0xe0):
            raise ValueError("ACE-Step did not return valid MP3 audio")
        return audio
