#!/usr/bin/python3
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen


QWEN = "strata-lan.service"
GLIMMER = "glimmer-strata.service"
PROFILE = Path("/opt/strata-glimmer/256k.json")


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
    model = "qwen4-35b-a3b-gsq-rco-q4_k_s" if unit == QWEN else "glimmer-gsq-rco-iq3_xxs"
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


def check_glimmer_files():
    config = json.loads(PROFILE.read_text())
    args = config["args"]
    files = [Path(args[args.index("--model") + 1]), Path(config["tokenizer"]) / "tokenizer.json"]
    if "--draft" in args:
        files.append(Path(args[args.index("--draft") + 1]))
    for path in files:
        if not path.is_file():
            raise RuntimeError(f"Arquivo ausente em {path}")
    if config["host"] != "192.168.2.221" or config["port"] != 8080:
        raise RuntimeError("O perfil Glimmer precisa usar o endpoint da LAN.")


def main():
    if sys.argv[1:] not in (["glimmer"], ["qwen"]):
        raise SystemExit("Use glimmer ou qwen.")
    target = GLIMMER if sys.argv[1] == "glimmer" else QWEN
    if state(target) == "active":
        status(target)
    else:
        other = QWEN if target == GLIMMER else GLIMMER
        if any(state(unit) in ("activating", "deactivating", "reloading")
               for unit in (target, other)):
            raise RuntimeError("Há uma troca em andamento. Tente novamente depois.")
        if state(other) == "active" and status(other):
            raise RuntimeError("Há uma requisição em andamento. Tente novamente depois.")
        if target == GLIMMER:
            check_glimmer_files()
        try:
            start(target)
        except Exception:
            if target == GLIMMER:
                print("Falha ao iniciar o Glimmer. Restaurando o Qwen4.", file=sys.stderr)
                subprocess.run(["systemctl", "stop", GLIMMER], check=True)
                start(QWEN)
            raise
    if target == GLIMMER:
        print("Glimmer IQ3_XXS pronto no Strata, contexto de 256K.")
    else:
        print("Qwen4 pronto em 192.168.2.221:8080, contexto de 1M.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
