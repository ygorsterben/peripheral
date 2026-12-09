"""O teclado no cabo espera entre comandos como o software oficial (comandos colados derrubam o teclado do USB).
Rodar: py tests/test_teclado_cabo_pausas.py"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from perifericos import teclado  # noqa: E402


class Dev:
    def __init__(self):
        self.eventos = []  # (instante, "set"/"get", cmd)
        self.bloco = bytearray(128)
        self.bloco[126:128] = teclado.MARCA_FIM

    def send_feature_report(self, p):
        self.eventos.append((time.monotonic(), "set", p[1]))
        if p[1] == 0x04:
            self.bloco[:] = p[8:136]
        return len(p)

    def get_feature_report(self, rid, n):
        self.eventos.append((time.monotonic(), "get", None))
        return bytes([rid, 0x84]) + bytes(6) + bytes(self.bloco) + bytes(n - 136)


def test_pausas_ao_trocar_efeito():
    dev = Dev()
    teclado.TecladoCabo(dev).alterar(efeito=1, cores=bytes(512))
    ev = dev.eventos
    assert [e[1:] for e in ev] == [("set", 0x84), ("get", None), ("set", 0x04), ("set", 0x0A),
                                   ("set", 0x84), ("get", None)], ev
    folga = 0.02  # o relógio do Windows anda em passos de ~15,6 ms
    intervalos = [ev[i + 1][0] - ev[i][0] for i in range(len(ev) - 1)]
    assert intervalos[0] >= teclado.PAUSA_RESPOSTA - folga          # pedido → resposta
    assert intervalos[1] >= teclado.PAUSA_DEPOIS_DE_LER - folga     # resposta → gravar bloco
    assert intervalos[2] >= teclado.PAUSA_DEPOIS_DE_GRAVAR - folga  # bloco → cores
    assert intervalos[3] >= teclado.PAUSA_DEPOIS_DE_GRAVAR_GRANDE - folga  # cores (512 B) → reler


def test_quadro_ao_vivo_sem_pausa():
    dev = Dev()
    t = teclado.TecladoCabo(dev)
    inicio = time.monotonic()
    for _ in range(5):
        t.quadro_ao_vivo(bytes(teclado.QUADRO_AO_VIVO))
    assert time.monotonic() - inicio < 0.05


if __name__ == "__main__":
    test_pausas_ao_trocar_efeito()
    test_quadro_ao_vivo_sem_pausa()
    print("ok")
