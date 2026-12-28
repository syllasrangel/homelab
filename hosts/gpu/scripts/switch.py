#!/usr/bin/python3
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen


QWEN = "strata-lan.service"
GLIMMER = "glimmer-strata.service"
UNCENSORED = "glimmer-uncensored-strata.service"
PROFILES = {
    GLIMMER: Path("/opt/strata-glimmer/256k.json"),
    UNCENSORED: Path("/opt/strata-glimmer/uncensored-256k.json"),
}
MODELS = {
    "glimmer": GLIMMER,
    "glimmer-uncensored": UNCENSORED,
    "qwen": QWEN,
}
MODEL_IDS = {
    QWEN: "qwen4-35b-a3b-gsq-rco-q4_k_s",
    GLIMMER: "glimmer-gsq-rco-iq3_xxs",
    UNCENSORED: "glimmer-uncensored-iq3_xxs",
}


def state(unit):
    return subprocess.check_output(
        ["systemctl", "show", "-p", "ActiveState", "--value", unit], text=True
    ).strip()


def status(unit):
    key = next(
        line.split("=", 1)[1].strip().strip("\"'")
        for line in Path("/etc/strata/lan.env").read_text().splitlines()
        if line.startswith("STRATA_API_KEY=")
    )
    request = Request("http://192.168.2.221:8080/v1/status",
                      headers={"Authorization": "Bearer " + key})
    context = 1_048_576 if unit == QWEN else 262_144
    with urlopen(request, timeout=4) as response:
        data = json.load(response)
    if not data["loaded"] or data["context"]["max_positions"] != context:
        raise RuntimeError(f"{unit} ainda não está pronto com {context} tokens.")
    model = MODEL_IDS[unit]
    if data["model"] != model:
        raise RuntimeError(f"O Strata carregou {data['model']} em vez de {model}.")
    return data["activity"]["in_flight"]


def start(unit):
    subprocess.run(["systemctl", "start", unit], check=True)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if state(unit) != "active":
            raise RuntimeError(f"{unit} parou durante a inicialização.")
        try:
            status(unit)
            return
        except (OSError, ValueError, KeyError, RuntimeError):
            time.sleep(1)
    raise RuntimeError(f"Tempo esgotado aguardando {unit}.")


def check_glimmer_files(unit):
    config = json.loads(PROFILES[unit].read_text())
    if config['model_name'] != MODEL_IDS[unit]:
        raise RuntimeError(f'Modelo incorreto em {PROFILES[unit]}')
    args = config["args"]
    files = [Path(args[args.index("--model") + 1]), Path(config["tokenizer"]) / "tokenizer.json"]
    for flag in ("--draft", "--mmproj"):
        if flag in args:
            files.append(Path(args[args.index(flag) + 1]))
    for path in files:
        if not path.is_file():
            raise RuntimeError(f"Arquivo ausente em {path}")
    if config["host"] != "192.168.2.221" or config["port"] != 8080:
        raise RuntimeError("O perfil Glimmer precisa usar o endpoint da LAN.")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in MODELS:
        raise SystemExit("Use glimmer, glimmer-uncensored ou qwen.")
    target = MODELS[sys.argv[1]]
    states = {unit: state(unit) for unit in MODELS.values()}
    if any(value in ("activating", "deactivating", "reloading") for value in states.values()):
        raise RuntimeError("Há uma troca em andamento. Tente novamente depois.")
    active = [unit for unit, value in states.items() if value == "active"]
    if len(active) > 1:
        raise RuntimeError("Há mais de um serviço de modelo ativo.")
    if active == [target]:
        status(target)
    else:
        if active and status(active[0]):
            raise RuntimeError("Há uma requisição em andamento. Tente novamente depois.")
        if target in PROFILES:
            check_glimmer_files(target)
        try:
            start(target)
        except Exception:
            fallback = active[0] if active else (QWEN if target == GLIMMER else GLIMMER)
            print(f"Falha ao iniciar {target}. Restaurando {fallback}.", file=sys.stderr)
            subprocess.run(["systemctl", "stop", target], check=True)
            start(fallback)
            raise
    context = "1M" if target == QWEN else "256K"
    print(f"{MODEL_IDS[target]} pronto em 192.168.2.221:8080, contexto de {context}.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
