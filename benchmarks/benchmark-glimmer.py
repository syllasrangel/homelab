"""Compare Glimmer profiles on an isolated server during maintenance."""
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

root = Path("/opt/strata-glimmer")
work = root / "context-check"
model = "glimmer-gsq-rco-iq3_xxs"
base = "http://127.0.0.1:18080"
draft = root / "models/dflash-Muse-Glimmer-1.5-30B-Q4_K.gguf"
profiles = {
    "default": [],
    "no-suffix": ["--suffix", "0"],
    "chunk128": ["--prefill-chunk", "128"],
    "chunk512": ["--prefill-chunk", "512"],
    "dflash": ["--draft", str(draft)],
    "dflash7": ["--draft", str(draft), "--draft-k", "7"],
}


def api(path, body=None):
    payload = json.dumps(body).encode() if body else None
    with urlopen(Request(base + path, payload, {"Content-Type": "application/json"}), timeout=180) as r:
        return json.load(r)


def ready(proc):
    for _ in range(90):
        if proc.poll() is not None:
            raise RuntimeError("Engine stopped during startup")
        try:
            status = api("/v1/status")
            if status["loaded"] and status["model"] == model and status["context"]["max_positions"] == 262144:
                return
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError("Engine did not become ready")


def prompt(seed):
    keys = ["R79205184", "R36820741", "R41562903"]
    lines = [f"Batch {seed}. Read every line, then answer the final question.\n"]
    for i in range(200):
        if i in (12, 100, 188):
            lines.append(f"Checkpoint {i}: {keys[(12, 100, 188).index(i)]}\n")
        lines.append(f"Record {i}: shipment {seed * 417 + i} arrived at dock {i % 7}. The team checked the inventory and signed the report.\n")
    lines.append("Return only the three checkpoint codes, in increasing checkpoint order.")
    return "".join(lines), keys


def request(name, text, limit, keys=None):
    start = time.monotonic()
    answer = api("/v1/chat/completions", {
        "model": model, "messages": [{"role": "user", "content": text}],
        "temperature": 0, "max_tokens": limit, "reasoning_effort": "low",
        "cache_prompt": False, "stream": False,
    })
    elapsed = time.monotonic() - start
    choice = answer["choices"][0]
    content = choice["message"].get("content") or ""
    timing = answer["timings"]
    result = {
        "task": name, "finish": choice["finish_reason"], "wall": round(elapsed, 3),
        "pp": timing["prompt_per_second"], "tg": timing["predicted_per_second"],
        "prompt": timing["prompt_n"], "cached": timing["cache_n"], "generated": timing["predicted_n"],
        "answer": content, "digest": hashlib.sha256(content.encode()).hexdigest(),
        "ok": choice["finish_reason"] == "stop" and (
            re.findall(r"\bR\d{8}\b", content) == keys if keys else "def merge_intervals" in content
        ),
    }
    return result


def benchmark(name):
    config = json.loads((root / "256k.json").read_text())
    config.update(host="127.0.0.1", port=18080, open_browser=False)
    args = config["args"]
    if "--prefill-chunk" in args:
        index = args.index("--prefill-chunk")
        del args[index:index + 2]
    config["args"] += profiles[name]
    config["args_written"] = config["args"]
    config["args_derived"] = config["args"]
    config["log"] = str(work / f"{name}.engine.log")
    path = work / f"{name}.json"
    path.write_text(json.dumps(config, indent=2))
    with (work / f"{name}.log").open("w") as log:
        proc = subprocess.Popen([str(root / "bin/strata"), "serve", "--profile", str(path)],
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            ready(proc)
            engine = Path(config["log"]).read_text()
            if ("draft=1" in engine) != ("--draft" in profiles[name]):
                raise RuntimeError("DFlash state differs from requested profile")
            if "kv_global=q4_1" not in engine or "kv_swa=fp16" not in engine:
                raise RuntimeError("KV format changed")
            api("/v1/chat/completions", {"model": model, "messages": [{"role": "user", "content": "Reply OK."}],
                                         "max_tokens": 16, "temperature": 0, "reasoning_effort": "low"})
            rows = []
            for i in (1, 2):
                text, keys = prompt(i)
                rows.append(request(f"archive-{i}", text, 512, keys))
                rows.append(request(f"code-{i}", "Write a Python function merge_intervals(intervals) that merges overlaps and touching endpoints, handles empty input, and keeps the input intact. Include three assert examples after the function.", 512))
                (work / f"{name}.results").write_text(json.dumps(rows, indent=2))
            print(name, "PP", statistics.median(x["pp"] for x in rows[::2]), "decode",
                  statistics.median(x["tg"] for x in rows[1::2]), "seconds",
                  round(sum(x["wall"] for x in rows), 2), "passed", sum(x["ok"] for x in rows), flush=True)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    work.mkdir(mode=0o700, exist_ok=True)
    for name in sys.argv[1:] or profiles:
        if name.startswith("dflash") and not draft.is_file():
            print(f"{name}: faltou o arquivo {draft}", flush=True)
            continue
        benchmark(name)
