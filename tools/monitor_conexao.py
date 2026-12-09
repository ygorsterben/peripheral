"""Anota cada vez que o mouse ou o teclado some/volta do Windows, com hora em milissegundos.

Uso:  py tools/monitor_conexao.py            (Ctrl+C para parar)
Grava também em %APPDATA%\\GerenciadorPerifericos\\quedas.log. Se os dois caem no mesmo instante, a causa vem de
cima (hub, cabo, alimentação); se cai um só, é o aparelho ou algo que falou com ele.
"""
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import hid

APARELHOS = {  # (VID, PID) -> nome
    (0x248A, 0x5D2E): "mouse no cabo",
    (0x249A, 0x5C2F): "mouse no receptor",
    (0x258A, 0x010C): "teclado no cabo",
    (0x3554, 0xFA09): "teclado no receptor",
    (0x05E3, 0x0610): "hub Genesys",  # o hub não é HID; fica aqui só se algum dia aparecer
}
LOG = Path(os.environ.get("APPDATA", ".")) / "GerenciadorPerifericos" / "quedas.log"


def presentes():
    return {APARELHOS[(d["vendor_id"], d["product_id"])] for d in hid.enumerate()
            if (d["vendor_id"], d["product_id"]) in APARELHOS}


def anotar(texto):
    linha = f"{datetime.now():%Y-%m-%d %H:%M:%S.%f}"[:-3] + f" {texto}"
    print(linha, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def main():
    antes = presentes()
    anotar(f"monitor iniciado; conectados: {', '.join(sorted(antes)) or 'nenhum'}")
    ultimo_pulso = time.monotonic()
    while True:
        time.sleep(0.2)
        agora = presentes()
        for nome in sorted(antes - agora):
            anotar(f"SUMIU  {nome}")
        for nome in sorted(agora - antes):
            anotar(f"VOLTOU {nome}")
        if antes - agora and len(antes - agora) > 1:
            anotar("  -> caíram juntos (causa acima dos aparelhos: hub/cabo/alimentação)")
        antes = agora
        if time.monotonic() - ultimo_pulso > 1800:  # prova de que o monitor seguia vivo
            anotar(f"vivo; conectados: {', '.join(sorted(agora)) or 'nenhum'}")
            ultimo_pulso = time.monotonic()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        anotar("monitor parado")
        sys.exit(0)
