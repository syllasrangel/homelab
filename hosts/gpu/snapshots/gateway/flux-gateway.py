#!/usr/bin/env python3
"""Run the FLUX.3 image endpoint with a temporary Strata VRAM reservation."""
import base64
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
import hmac
import io
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from PIL import Image, ImageStat
from ace_music import render_music, request_from_json
from chatter_voice import CONTENT_TYPES, MODEL as VOICE_MODEL, VOICE, render_voice, voice_request

LOG = logging.getLogger("flux-gateway")
STRATA = "http://192.168.2.221:8080/v1"
HOST = "192.168.2.223"
PORT = 1235
WORKER = "/opt/flux/runtime-cuda/build/bin/sd-cli"
DATA = Path("/opt/flux/models")
STATE = Path("/var/lib/flux-gateway/restore.json")
RESTORE_ONLY = sys.argv[1:] == ["restore"]
if RESTORE_ONLY:
    STRATA_KEY = Path("/etc/flux/strata-api-key").read_text().strip()
    FLUX_KEY = ""
else:
    CREDENTIALS = Path(os.environ["CREDENTIALS_DIRECTORY"])
    STRATA_KEY = (CREDENTIALS / "strata").read_text().strip()
    FLUX_KEY = (CREDENTIALS / "flux").read_text().strip()

REQUEST_LOCK = threading.Lock()
CPU_VOICE_LOCK = threading.Lock()
RESERVE_MIB = 6144
MIN_FREE_MIB = 3300
CUDA_BUDGET = "2.6"
TIMEOUT_SECONDS = 180
MAX_GENERATION_SIDE = 2560
MAX_GENERATION_PIXELS = 3444736
MAX_EDIT_SIDE = 2048
MAX_EDIT_PIXELS = 2663424
LARGE_CUDA_BUDGET = "2.7"
TILED_VAE_THRESHOLD = 1024 * 1024


class GpuUnavailable(Exception):
    pass


def service_json(url, token, body=None, timeout=15):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        url, data, {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def strata(path, body=None, timeout=15):
    return service_json(STRATA + path, STRATA_KEY, body, timeout)


def store_reserve(status):
    vram = status.get("vram") or {}
    reserve = vram.get("reserve_mib")
    slots = vram.get("expert_slots")
    if type(reserve) is not int or type(slots) is not int:
        raise GpuUnavailable("Strata has not reported its VRAM reservation. Try again shortly.")
    pending = STATE.with_suffix(".tmp")
    pending.write_text(json.dumps({
        "reserve": reserve,
        "slots": slots,
    }))
    pending.replace(STATE)


def restore(force=False):
    if not STATE.exists():
        return True
    previous = json.loads(STATE.read_text())
    try:
        if not force and strata("/status").get("activity", {}).get("in_flight"):
            return False
        state = strata("/vram", {"reserve_mib": previous["reserve"]}, timeout=430)
        if state.get("status") == "not loaded":
            STATE.unlink(missing_ok=True)
            return True
        target = previous["slots"] or state.get("expert_slots_full", 0)
        if state.get("status") != "ok" or state.get("expert_slots", -1) < target:
            return False
        STATE.unlink(missing_ok=True)
        LOG.info("Strata restored to %s expert slots", state.get("expert_slots"))
        return True
    except (OSError, ValueError, KeyError) as error:
        LOG.warning("Strata VRAM restore pending (%s)", type(error).__name__)
        return False


def retry_restores():
    while True:
        time.sleep(10)
        if REQUEST_LOCK.acquire(blocking=False):
            try:
                restore()
            finally:
                REQUEST_LOCK.release()


def cuda_dimensions(width, height, max_side, max_pixels):
    return (
        0 < width <= max_side and 0 < height <= max_side and
        width * height <= max_pixels and
        width % 16 == 0 and height % 16 == 0
    )


def gpu_supported(payload, width, height):
    return (
        cuda_dimensions(width, height, MAX_GENERATION_SIDE, MAX_GENERATION_PIXELS) and
        payload.get("n", 1) == 1 and
        payload.get("output_format", "png") == "png" and
        "sd_cpp_extra_args" not in payload["prompt"] and
        set(payload) <= {"model", "prompt", "size", "n", "response_format", "output_format"}
    )


def cuda_edit_input(content_type, body):
    message = BytesParser(policy=policy.default).parsebytes(
        b"Content-Type: " + content_type.encode("ascii") + b"\r\n\r\n" + body
    )
    if not message.is_multipart() or message.defects:
        raise ValueError("Invalid multipart image upload")
    fields = {}
    reference = None
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if name in {"image", "image[]"}:
            if reference is not None or not part.get_filename():
                raise ValueError("CUDA editing requires exactly one reference image")
            reference = part.get_payload(decode=True)
            continue
        if (name not in {"model", "prompt", "size", "n", "output_format", "response_format"}
                or name in fields or part.get_filename()):
            raise ValueError("Unsupported multipart option for CUDA editing")
        value = part.get_payload(decode=True)
        if value is None or len(value) > 128 * 1024:
            raise ValueError("Invalid multipart option for CUDA editing")
        fields[name] = value.decode("utf-8")
    prompt = fields.get("prompt", "")
    if (not reference or not prompt.strip() or "sd_cpp_extra_args" in prompt
            or fields.get("n", "1") != "1" or fields.get("output_format", "png") != "png"
            or fields.get("response_format", "b64_json") != "b64_json"):
        raise ValueError("CUDA editing requires a prompt, one image and PNG output")
    with Image.open(io.BytesIO(reference)) as image:
        if image.format not in {"PNG", "JPEG", "WEBP"} or getattr(image, "n_frames", 1) != 1:
            raise ValueError("CUDA editing requires a single-frame PNG, JPEG or WebP reference")
        width, height = image.size
        if not cuda_dimensions(width, height, MAX_EDIT_SIDE, MAX_EDIT_PIXELS):
            raise ValueError(f"Reference size exceeds the CUDA profile ({width}x{height}). Use multiples of 16, up to {MAX_EDIT_SIDE} per side and {MAX_EDIT_PIXELS} pixels.")
        reference_pixels = width * height
        if size := fields.get("size"):
            if not re.fullmatch(r"[1-9][0-9]{0,3}x[1-9][0-9]{0,3}", size):
                raise ValueError("Expected size WIDTHxHEIGHT")
            width, height = map(int, size.split("x"))
        if not cuda_dimensions(width, height, MAX_EDIT_SIDE, MAX_EDIT_PIXELS):
            raise ValueError(f"Output size exceeds the CUDA profile ({width}x{height}). Use multiples of 16, up to {MAX_EDIT_SIDE} per side and {MAX_EDIT_PIXELS} pixels.")
        image.load()
        # The CLI reliably reads PNG, regardless of the upload's original encoding.
        normalized = io.BytesIO()
        image.convert("RGB").save(normalized, format="PNG")
    return {"prompt": prompt}, width, height, normalized.getvalue(), reference_pixels


@contextmanager
def gpu_lease():
    if not restore():
        raise GpuUnavailable("Strata is still restoring its VRAM reservation. Try again shortly.")
    status = strata("/status")
    if status.get("activity", {}).get("in_flight"):
        raise GpuUnavailable("Strata is processing a request. Try again when the other chat finishes.")
    if not status.get("loaded") or not status.get("vram", {}).get("elastic"):
        raise GpuUnavailable("Strata VRAM lending is unavailable.")
    store_reserve(status)
    try:
        reduced = strata("/vram", {"reserve_mib": RESERVE_MIB}, timeout=430)
        free_mib = reduced.get("vram_free_mib", 0)
        if reduced.get("status") != "ok" or free_mib < MIN_FREE_MIB:
            raise GpuUnavailable(f"CUDA requires {MIN_FREE_MIB} MiB free after lending; Strata reported {free_mib} MiB.")
        yield
    finally:
        restore()


def gpu_image(payload, width, height, reference=None, reference_pixels=0):
    with gpu_lease():
        with tempfile.TemporaryDirectory(prefix="render-", dir=STATE.parent) as temp:
            output = Path(temp, "image.png")
            tiled_vae = max(width * height, reference_pixels) > TILED_VAE_THRESHOLD
            backend = "te=cpu,vae=cuda0,diffusion=cuda0" if tiled_vae else "te=cpu,vae=cpu,diffusion=cuda0"
            budget = LARGE_CUDA_BUDGET if tiled_vae else CUDA_BUDGET
            command = [
                WORKER,
                "--diffusion-model", str(DATA / "flux3/flux3_image_klein_sd-Q5_K_M.gguf"),
                "--llm", str(DATA / "flux3/Qwen3VL-4B-Instruct-Q4_K_M.gguf"),
                "--vae", str(DATA / "flux2-vae.safetensors"),
                "--backend", backend,
                "--params-backend", "cpu",
                "--max-vram", budget,
                "--threads", "16", "--steps", "16", "--cfg-scale", "1",
                "--sampling-method", "euler", "--rng", "cpu", "--seed", "-1",
                "--width", str(width), "--height", str(height),
                "--output", str(output), "-p", payload["prompt"],
            ]
            if tiled_vae:
                command.extend(["--vae-tiling", "--vae-tile-size", "512", "--vae-tile-overlap", "0.125"])
            if reference is not None:
                input_image = Path(temp, "reference.png")
                input_image.write_bytes(reference)
                command.extend(["--ref-image", str(input_image)])
            phase = "edit" if reference is not None else "generation"
            LOG.info("Starting CUDA image %s at %sx%s", phase, width, height)
            worker_log = Path(temp, "worker.log")
            with worker_log.open("wb") as stream:
                try:
                    subprocess.run(command, timeout=TIMEOUT_SECONDS, check=True, stdout=stream, stderr=subprocess.STDOUT)
                except subprocess.CalledProcessError:
                    stream.flush()
                    for line in worker_log.read_text(errors="replace").splitlines()[-80:]:
                        if re.search(r"out of memory|failed|CUDA error|GGML_ASSERT|\[E\]|\[ERR", line, re.I) and not re.search(r"prompt|caption", line, re.I):
                            LOG.warning("FLUX CUDA %s at %sx%s: %s", phase, width, height, line[:240])
                    raise
            with Image.open(output) as image:
                if image.size != (width, height) or not any(ImageStat.Stat(image.convert("RGB")).stddev):
                    raise ValueError("Invalid CUDA image")
            return {
                "created": int(time.time()),
                "output_format": "png",
                "data": [{"b64_json": base64.b64encode(output.read_bytes()).decode()}],
            }

class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload, backend=None):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if backend:
            self.send_header("X-Flux-Backend", backend)
        self.end_headers()
        self.wfile.write(data)

    def verify_key(self):
        candidate = self.headers.get("Authorization", "").encode()
        if hmac.compare_digest(candidate, f"Bearer {FLUX_KEY}".encode()):
            return True
        self.send_json(401, {"error": {"message": "Authentication required"}})
        return False

    def do_GET(self):
        # Open WebUI discovers the public model names without credentials.
        if self.path == "/v1/audio/models":
            self.send_json(200, {"models": [{"id": VOICE_MODEL, "name": "Chatterbox V3 pt-BR"}]})
            return
        if self.path == "/v1/audio/voices":
            self.send_json(200, {"voices": [{"id": VOICE, "name": "Locutora pt-BR"}]})
            return
        if not self.verify_key():
            return
        if self.path == "/v1/models":
            self.send_json(200, {"data": [{"id": "sd-cpp-local", "object": "model", "owned_by": "local"}]})
        else:
            self.send_json(404, {"error": {"message": "Unknown endpoint"}})

    def do_POST(self):
        self.connection.settimeout(20)
        if not self.verify_key():
            return
        if self.path == "/v1/audio/speech":
            self.forward_voice()
            return
        if self.path == "/v1/audio/music":
            self.forward_music()
            return
        if self.path == "/v1/images/edits":
            self.forward_edit()
            return
        if self.path != "/v1/images/generations":
            self.send_json(404, {"error": {"message": "Unknown endpoint"}})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 128 * 1024:
                raise ValueError("Invalid request length")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or not isinstance(payload.get("prompt"), str) or not payload["prompt"].strip():
                raise ValueError("A prompt is required")
            size = payload.get("size") or "512x768"
            if not isinstance(size, str) or not re.fullmatch(r"[1-9][0-9]{0,3}x[1-9][0-9]{0,3}", size):
                raise ValueError("Expected size WIDTHxHEIGHT")
            width, height = map(int, size.split("x"))
        except (ValueError, OSError) as error:
            self.send_json(400, {"error": {"message": str(error)}})
            return
        if not gpu_supported(payload, width, height):
            self.reject_media(422, f"Image generation requires one PNG and dimensions up to {MAX_GENERATION_SIDE} per side and {MAX_GENERATION_PIXELS} pixels, in multiples of 16.")
            return
        if not REQUEST_LOCK.acquire(blocking=False):
            self.reject_media(429, "Another media request is using the GPU. Try again shortly.")
            return
        start = time.monotonic()
        try:
            result = gpu_image(payload, width, height)
            LOG.info("Generated image on CUDA in %.1f seconds", time.monotonic() - start)
        except GpuUnavailable as error:
            self.reject_media(503, str(error))
            return
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            LOG.warning("CUDA image generation failed (%s)", type(error).__name__)
            self.reject_media(503, "FLUX could not generate the image on CUDA.")
            return
        finally:
            REQUEST_LOCK.release()
        try:
            self.send_json(200, result, "cuda")
        except (BrokenPipeError, ConnectionResetError):
            LOG.info("Image client disconnected before response")

    def reject_media(self, code, message):
        LOG.info("Rejected %s (%s): %s", self.path, code, message)
        self.send_json(code, {"error": {"message": message}})

    def forward_edit(self):
        content_type = self.headers.get("Content-Type", "")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not content_type.lower().startswith("multipart/form-data;") or not 0 < length <= 64 * 1024 * 1024:
                raise ValueError("Expected multipart image input")
        except ValueError as error:
            self.send_json(400, {"error": {"message": str(error)}})
            return
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                self.reject_media(400, "Incomplete image upload")
                return
            edit = cuda_edit_input(content_type, body)
        except ValueError as error:
            self.reject_media(422, str(error))
            return
        except (OSError, Image.DecompressionBombError):
            self.reject_media(422, "Could not safely read the reference image.")
            return
        if not REQUEST_LOCK.acquire(blocking=False):
            self.reject_media(429, "Another media request is using the GPU. Try again shortly.")
            return
        start = time.monotonic()
        try:
            edited = gpu_image(*edit)
            LOG.info("Edited image on CUDA in %.1f seconds", time.monotonic() - start)
        except GpuUnavailable as error:
            self.reject_media(503, str(error))
            return
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            LOG.warning("CUDA image editing failed (%s)", type(error).__name__)
            self.reject_media(503, "FLUX could not edit the image on CUDA.")
            return
        finally:
            REQUEST_LOCK.release()
        try:
            self.send_json(200, edited, "cuda")
        except (BrokenPipeError, ConnectionResetError):
            LOG.info("Image edit client disconnected before response")

    def forward_voice(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                raise ValueError("Invalid request length")
            request = voice_request(json.loads(self.rfile.read(length)))
        except (ValueError, OSError) as error:
            self.send_json(400, {"error": {"message": str(error)}})
            return
        device = request["device"]
        lock = REQUEST_LOCK if device == "cuda" else CPU_VOICE_LOCK
        if not lock.acquire(blocking=False):
            self.reject_media(429, f"The {device.upper()} renderer is busy. Try again shortly.")
            return
        try:
            if device == "cuda":
                with gpu_lease():
                    audio, metrics = render_voice(request, STATE.parent)
            else:
                audio, metrics = render_voice(request, STATE.parent)
            LOG.info("Chatterbox rendered %ss on %s in %ss, Torch peak %s MiB",
                     metrics["duration"], device, metrics["seconds"], metrics["torch_peak_reserved_mib"])
        except GpuUnavailable as error:
            self.reject_media(503, str(error))
            return
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            LOG.warning("Chatterbox %s request failed (%s)", device, type(error).__name__)
            self.reject_media(503, f"Chatterbox could not render this narration on {device.upper()}.")
            return
        finally:
            lock.release()
        try:
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPES[request["response_format"]])
            self.send_header("Content-Length", str(len(audio)))
            self.send_header("X-Flux-Backend", device)
            self.end_headers()
            self.wfile.write(audio)
        except (BrokenPipeError, ConnectionResetError):
            LOG.info("Voice client disconnected before response")

    def forward_music(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                raise ValueError("Invalid request length")
            request = request_from_json(json.loads(self.rfile.read(length)))
        except (ValueError, OSError) as error:
            self.send_json(400, {"error": {"message": str(error)}})
            return
        if not REQUEST_LOCK.acquire(blocking=False):
            self.reject_media(429, "Another media request is using the GPU. Try again shortly.")
            return
        start = time.monotonic()
        try:
            with gpu_lease():
                audio = render_music(request, STATE.parent)
            LOG.info("Generated %ss music on CUDA in %.1f seconds", request["duration"], time.monotonic() - start)
        except GpuUnavailable as error:
            self.reject_media(503, str(error))
            return
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            LOG.warning("ACE-Step CUDA request failed (%s, %ss audio)", type(error).__name__, request["duration"])
            self.reject_media(503, "ACE-Step could not render this track on CUDA. Try a shorter duration.")
            return
        finally:
            REQUEST_LOCK.release()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(audio)))
            self.send_header("X-Flux-Backend", "cuda")
            self.end_headers()
            self.wfile.write(audio)
        except (BrokenPipeError, ConnectionResetError):
            LOG.info("Music client disconnected before response")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if RESTORE_ONLY:
        sys.exit(0 if restore(force=True) else 1)
    threading.Thread(target=retry_restores, daemon=True).start()
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
