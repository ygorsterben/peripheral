"""Efeito Aviso: pintura dos avisos e sinais do Windows. Rodar: py tests/test_aviso.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import efeitos, sinais  # noqa: E402
from app.efeitos import Aviso, pintar_aviso  # noqa: E402
from perifericos.teclado import INDICE_TECLA  # noqa: E402

ROXO = bytes.fromhex("9B4DFF")


def cor(q, nome):
    i = INDICE_TECLA[nome]
    return q[3 * i:3 * i + 3]


def test_pintura():
    q = pintar_aviso(ROXO, False)
    assert cor(q, "a") == cor(q, "f1") and 0 < sum(cor(q, "a")) < sum(ROXO)  # fundo fraco
    assert sum(cor(pintar_aviso(ROXO, True), "a")) > sum(cor(q, "a"))        # forte > fraco
    q = pintar_aviso(ROXO, False, caps=True, num=True, mic=True)
    assert cor(q, "caps") == cor(q, "numlock") == b"\xff\xff\xff"
    assert cor(q, "scroll") == b"\xff\x00\x00" and cor(q, "a") != b"\xff\xff\xff"
    assert cor(pintar_aviso(b"\xff\xff\xff", True, caps=True), "caps") != b"\xff\xff\xff"  # destaca do fundo branco
    q = pintar_aviso(ROXO, False, bateria_baixa=True, t=0.25)
    assert cor(q, "f1")[0] > 200 and cor(q, "f1")[1:] == b"\x00\x00" and cor(q, "esc") == cor(q, "a")
    assert cor(pintar_aviso(ROXO, False, clarao=1.0), "a") == b"\xff\xff\xff"  # clarão da notificação


def test_bateria_e_clarao():
    a = Aviso.__new__(Aviso)  # sem vigia: os sinais entram à mão
    a.ajustar("fraco", 3, None)
    a._vigia = type("V", (), {"caps": False, "num": False, "mic": False, "notificou": None})()
    for baterias, baixa in (({"mouse": 15}, True), ({"mouse": 80, "teclado": 50}, False),
                            ({"mouse": None}, False), ({"mouse": 0}, False), ({}, False)):
        efeitos.BATERIAS = lambda b=baterias: b
        q = a.quadro()
        assert (cor(q, "f5")[2] == 0) == baixa, baterias
    efeitos.BATERIAS = dict
    a._vigia.notificou = time.monotonic()
    assert cor(a.quadro(), "a") == b"\xff\xff\xff"
    a._vigia.notificou = time.monotonic() - 5
    assert cor(a.quadro(), "a") != b"\xff\xff\xff"


def test_validar():
    Aviso.validar("forte", 3, "FF0000")
    for ruim in ({"modo": "barras"}, {"cor": "XYZ"}):
        try:
            Aviso.validar(**ruim)
        except ValueError:
            continue
        raise AssertionError(ruim)


def test_sinais_do_windows():  # só leitura: não podem dar erro neste PC
    assert all(isinstance(x, bool) for x in sinais.travas())
    sinais.iniciar_com()
    assert sinais.microfone_em_uso() in (True, False)
    assert isinstance(sinais.ultima_notificacao(), int)


def test_vigia_para():
    a = Aviso("fraco")
    time.sleep(0.6)
    a.parar()
    a._vigia.join(3)
    assert not a._vigia.is_alive()


if __name__ == "__main__":
    test_pintura()
    test_bateria_e_clarao()
    test_validar()
    test_sinais_do_windows()
    test_vigia_para()
    print("ok")
