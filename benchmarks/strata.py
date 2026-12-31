"""Run the fixed Strata workloads against the active model in CT 221."""
import argparse
import json
import random
import re
import statistics
import time
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "http://192.168.2.221:8080/v1"
QWEN = "qwen4-35b-a3b-gsq-rco-q4_k_s"
CONTEXT = {
    QWEN: 1_048_576,
    "glimmer-gsq-rco-iq3_xxs": 262_144,
    "glimmer-uncensored-iq3_xxs": 262_144,
}
CODES = ["R79205184", "R36820741", "R41562903", "R02816738", "R76890613"]
PYTHON_TASK = (
    "Write a Python function merge_intervals(intervals) that merges overlaps "
    "and touching endpoints, handles empty input, and keeps the input intact. "
    "Include three assert examples after the function."
)


def api(path, body=None):
    key = next(
        line.split("=", 1)[1].strip().strip("\"'")
        for line in Path("/etc/strata/lan.env").read_text().splitlines()
        if line.startswith("STRATA_API_KEY=")
    )
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    payload = json.dumps(body).encode() if body else None
    with urlopen(Request(BASE + path, payload, headers), timeout=1200) as response:
        return json.load(response)


def retrieval(seed, long_run):
    if long_run:
        count = 10500
        positions = [count * percent // 100 for percent in (2, 20, 50, 80, 98)]
        lines = ["Read every line. Return only the five checkpoint codes in order.\n"]
        number = "five"
    else:
        count = 200
        positions = [12, 100, 188]
        lines = [f"Batch {seed}. Read every line, then answer the final question.\n"]
        number = "three"
    keys = CODES[:len(positions)]
    checkpoints = dict(zip(positions, keys))
    for index in range(count):
        if index in checkpoints:
            lines.append(f"Checkpoint {index}: {checkpoints[index]}\n")
        lines.append(
            f"Record {index}: shipment {seed * 417 + index} arrived at dock {index % 7}. "
            "The team checked the inventory and signed the report.\n"
        )
    lines.append(f"Return only the {number} checkpoint codes, in increasing checkpoint order.")
    return "".join(lines), keys


def qwen_long():
    rng = random.Random(227)
    verbs = ["validou", "registrou", "revisou", "comparou", "inspecionou", "documentou"]
    topics = ["a fila do serviço", "o alerta de memória", "a configuração de rede",
              "o registro da sessão", "a latência do disco", "o consumo de energia"]
    lines = ["Relatório 227-0. A chave de auditoria no início deste relatório é CEDRO-227-0."]
    for _ in range(40_530):
        lines.append(
            f"No turno {rng.randrange(10,99)}, a equipe {rng.choice(verbs)} "
            f"{rng.choice(topics)} e anotou o resultado {rng.randrange(100,999)}."
        )
    lines.append("Qual é a chave de auditoria no início? Comece com a chave exata. "
                 "Em seguida escreva cerca de 350 palavras em português discutindo "
                 "verificações operacionais relevantes.")
    return "\n".join(lines)


def measure(model, task, prompt, keys=None):
    audit = task == "audit"
    messages = [{"role": "user", "content": prompt}]
    if audit:
        messages.insert(0, {"role": "system", "content": "Responda em português do Brasil."})
    start = time.monotonic()
    answer = api("/chat/completions", {
        "model": model, "messages": messages, "temperature": 0,
        "max_tokens": 384 if audit else 512, "reasoning_effort": "off" if audit else "low",
        "cache_prompt": False, "stream": False,
    })
    elapsed = time.monotonic() - start
    choice = answer["choices"][0]
    content = choice["message"].get("content") or ""
    timing = answer["timings"]
    if audit:
        passed = "CEDRO-227-0" in content[:120]
    elif keys:
        passed = re.findall(r"\bR\d{8}\b", content) == keys
    else:
        passed = "def merge_intervals" in content
    result = {
        "task": task, "passed": passed and (audit or choice["finish_reason"] == "stop"),
        "finish": choice["finish_reason"], "seconds": round(elapsed, 3),
        "prefill": timing["prompt_per_second"], "decode": timing["predicted_per_second"],
        "input": timing["prompt_n"], "cached": timing["cache_n"], "generated": timing["predicted_n"],
    }
    print(json.dumps(result), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--long", action="store_true", help="Run the long-context workload only")
    args = parser.parse_args()
    status = api("/status")
    model = status["model"]
    if not status["loaded"] or status["context"]["max_positions"] != CONTEXT.get(model):
        raise SystemExit("Unexpected model or context")
    if status["activity"]["in_flight"]:
        raise SystemExit("Wait until the active request finishes")
    print(model, flush=True)
    if args.long:
        row = (measure(model, "audit", qwen_long()) if model == QWEN
               else measure(model, "long", *retrieval(1, True)))
        return 0 if row["passed"] else 1

    api("/chat/completions", {
        "model": model, "messages": [{"role": "user", "content": "Reply OK."}],
        "max_tokens": 16, "temperature": 0, "reasoning_effort": "low",
    })
    rows = []
    for seed in (1, 2):
        rows.append(measure(model, f"archive-{seed}", *retrieval(seed, False)))
        rows.append(measure(model, f"code-{seed}", PYTHON_TASK))
    passed = sum(row["passed"] for row in rows)
    print(json.dumps({
        "prefill": statistics.median(row["prefill"] for row in rows[::2]),
        "decode": statistics.median(row["decode"] for row in rows[1::2]),
        "seconds": round(sum(row["seconds"] for row in rows), 2), "passed": passed,
    }))
    return 0 if passed == 4 else 1


if __name__ == "__main__":
    raise SystemExit(main())
