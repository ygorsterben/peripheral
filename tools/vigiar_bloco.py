"""Só leitura (rodar com o app fechado): py tools/vigiar_bloco.py [segundos]. lê o bloco de configuração a cada ~1 s e anota cada byte que muda. Para com Ctrl+C ou após N s."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from perifericos import ErroPeriferico  # noqa: E402
from perifericos.teclado import Teclado  # noqa: E402

limite = float(sys.argv[1]) if len(sys.argv) > 1 else 600
t = Teclado.abrir()
inicio = time.monotonic()
antes = t.ler_bloco()
print(f"início: 24..31 = {antes[24:32].hex(' ')}", flush=True)
try:
    while time.monotonic() - inicio < limite:
        time.sleep(1)
        try:
            agora = t.ler_bloco()
        except ErroPeriferico:
            continue
        difs = [f"[{i}] {antes[i]:02x}->{agora[i]:02x}" for i in range(128) if antes[i] != agora[i]]
        if difs:
            print(f"{time.monotonic() - inicio:6.1f}s  " + "  ".join(difs), flush=True)
            antes = agora
finally:
    t.fechar()
