"""Request validation and subprocess runner for the local Chatterbox pt-BR voice."""
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path("/opt/chatterbox")
MODEL = "chatterbox-v3-pt-br"
VOICE = "locutora-br"
CONTENT_TYPES = {"wav": "audio/wav", "mp3": "audio/mpeg"}
LOG = logging.getLogger("flux-gateway")


def voice_request(data):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    text = data.get("input")
    if not isinstance(text, str) or not text.strip() or len(text.strip()) > 1800:
        raise ValueError("Use a script of 1–1800 characters")
    if data.get("model", MODEL) != MODEL or data.get("voice", VOICE) != VOICE:
        raise ValueError("Unknown pt-BR model or voice")
    device = data.get("device", "cpu")
    fmt = data.get("response_format", "mp3")
    if device not in ("cpu", "cuda") or fmt not in CONTENT_TYPES:
        raise ValueError("Use device cpu or cuda and format wav or mp3")
    result = {"input": text.strip(), "response_format": fmt, "device": device}
    for name, low, high, default in (
        ("exaggeration", 0.25, 1.0, 0.6),
        ("cfg_weight", 0.2, 1.0, 0.45),
        ("temperature", 0.15, 1.0, 0.75),
    ):
        value = data.get(name, default)
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError(f"{name} must be between {low} and {high}")
        result[name] = value
    return result


def render_voice(request, work_dir):
    device = request["device"]
    fmt = request["response_format"]
    with tempfile.TemporaryDirectory(prefix="voice-", dir=work_dir) as temp:
        path = Path(temp)
        spec, output = path / "request.json", path / f"speech.{fmt}"
        spec.write_text(json.dumps(request))
        env = {
            **os.environ,
            "PYTHONPATH": str(ROOT / "upstream"),
            "LD_LIBRARY_PATH": "/opt/flux/nvidia-driver",
            "HF_HUB_OFFLINE": "1",
            "TQDM_DISABLE": "1",
        }
        if device == "cpu":
            env["CUDA_VISIBLE_DEVICES"] = ""
        command = [
            str(ROOT / "venv/bin/python"), str(ROOT / "render_voice.py"), "--device", device,
            "--request", str(spec), "--output", str(output),
        ]
        run = subprocess.run(command, cwd=path, env=env, capture_output=True, timeout=250)
        if run.returncode:
            error_lines = run.stderr.decode(errors="replace").splitlines()
            for line in [line for line in error_lines if re.search(r"CUDA|OutOfMemory|Error:", line, re.I)][-3:]:
                LOG.warning("Chatterbox %s: %s", device, line[:300])
            run.check_returncode()
        metrics = json.loads(run.stdout.decode().splitlines()[-1])
        audio = output.read_bytes()
        if len(audio) < 1024 or len(audio) > 25 * 1024 * 1024:
            raise ValueError("Invalid generated audio size")
        return audio, metrics
