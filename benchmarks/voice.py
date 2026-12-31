"""Measure Piper and replay the fixed Portuguese recordings against Whisper."""
import hashlib
import json
import re
import socket
import statistics
import time
import wave
from pathlib import Path

HOST = "192.168.2.227"
ROOM = Path("/var/lib/voice-benchmark/room")
CORPUS_HASH = "03f473bcc0917aed0928282e645cebf07ecd58a1a48e241dc9afe64355846e10"


def send(sock, event, data, payload=b""):
    header = json.dumps({"type": event, "data": data, "payload_length": len(payload)})
    sock.sendall(header.encode() + b"\n" + payload)


def read(stream):
    header = json.loads(stream.readline())
    data = stream.read(header.get("data_length", 0))
    payload = stream.read(header.get("payload_length", 0))
    if header["type"] == "error":
        raise RuntimeError("Wyoming request failed")
    return header["type"], header.get("data") or json.loads(data or b"{}"), payload


def first_audio():
    with socket.create_connection((HOST, 10200), timeout=30) as sock:
        start = time.monotonic()
        send(sock, "synthesize", {
            "text": "A luz da sala foi acesa.", "voice": {"name": "pt_BR-faber-medium"}
        })
        with sock.makefile("rb") as stream:
            while True:
                event, _, payload = read(stream)
                if event == "audio-chunk" and payload:
                    return (time.monotonic() - start) * 1000
                if event == "audio-stop":
                    raise RuntimeError("Piper returned no audio")


def transcribe(audio):
    fmt = {"rate": 16000, "width": 2, "channels": 1}
    with socket.create_connection((HOST, 10300), timeout=60) as sock:
        start = time.monotonic()
        send(sock, "transcribe", {"language": "pt"})
        send(sock, "audio-start", fmt)
        send(sock, "audio-chunk", fmt, audio)
        send(sock, "audio-stop", {})
        with sock.makefile("rb") as stream:
            while True:
                event, data, _ = read(stream)
                if event == "transcript":
                    return time.monotonic() - start, data["text"]


def words(text):
    return re.findall(r"\w+", text.casefold())


def edits(reference, actual):
    row = list(range(len(actual) + 1))
    for index, word in enumerate(reference, 1):
        next_row = [index]
        for j, other in enumerate(actual):
            next_row.append(min(row[j] + (word != other), row[j + 1] + 1, next_row[j] + 1))
        row = next_row
    return row[-1]


def main():
    timings = [first_audio() for _ in range(5)]
    print("Piper median ms", round(statistics.median(timings), 1), flush=True)
    metadata = json.loads((ROOM / "meta.json").read_text())
    if len(metadata) != 24:
        raise SystemExit("Expected 24 recordings")
    samples = []
    digest = hashlib.sha256()
    for index, (_, _, reference) in enumerate(metadata):
        with wave.open(str(ROOM / f"{index}.wav"), "rb") as wav:
            if (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) != (16000, 2, 1):
                raise SystemExit("Unexpected audio format")
            audio = wav.readframes(wav.getnframes())
        digest.update(audio)
        digest.update(reference.encode())
        samples.append((audio, words(reference)))
    if digest.hexdigest() != CORPUS_HASH:
        raise SystemExit("Audio or reference text differs from the baseline")
    transcribe(samples[0][0])
    times = []
    errors = []
    for audio, reference in samples:
        seconds, heard = transcribe(audio)
        times.append(seconds)
        errors.append(edits(reference, words(heard)))
    print(json.dumps({
        "exact": errors.count(0), "edits": sum(errors),
        "words": sum(len(reference) for _, reference in samples),
        "median_s": round(statistics.median(times), 3),
        "p90_s": round(sorted(times)[int(len(times) * .9)], 3),
    }))


if __name__ == "__main__":
    main()
