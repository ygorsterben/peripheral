"""Mapa de digitação: nomes das teclas, contagem e cores. Rodar: py tests/test_mapa_digitacao.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import dados  # noqa: E402
from app.efeitos import (LAYOUT, NOME_DO_INDICE, Contagem, MapaDigitacao, nome_da_tecla,  # noqa: E402
                         pintar_mapa)
from perifericos.teclado import INDICE_TECLA  # noqa: E402


def cor(quadro, nome):
    i = INDICE_TECLA[nome]
    return quadro[3 * i:3 * i + 3]


def test_nomes():
    assert nome_da_tecla(0x1E, 0) == "a" and nome_da_tecla(0x02, 0) == "1" and nome_da_tecla(0x58, 0) == "f12"
    assert nome_da_tecla(0x48, 1) == "up" and nome_da_tecla(0x48, 0) == "num8"  # mesma varredura, marca estendida
    assert nome_da_tecla(0x1C, 1) == "numenter" and nome_da_tecla(0x1C, 0) == "enter"
    assert nome_da_tecla(0, 0, 0xB7) == "calc"
    assert nome_da_tecla(0x45, 0, 0x13) is None and nome_da_tecla(0x45, 1, 0x90) == "numlock"  # Pause ≠ Num Lock
    todos = {nome_da_tecla(v, e) for v in range(0x80) for e in (0, 1)} - {None}
    assert todos <= set(LAYOUT), todos - set(LAYOUT)  # todo nome existe no desenho


def test_cores():
    q = pintar_mapa({"space": 100, "a": 1}, "sempre")
    assert cor(q, "space") == bytes((255, 0, 0))      # mais usada = vermelho
    assert cor(q, "a")[2] > cor(q, "a")[0]             # pouco usada = azul
    assert cor(q, "b") == bytes(3)                      # nunca usada = apagada
    assert len({cor(pintar_mapa({k: n for n, k in enumerate("qwertyuiopasdfghjkl", 1)}, "hoje"), k)
                for k in "qwertyuiopasdfghjkl"}) <= 8   # 8 degraus no máximo
    assert cor(pintar_mapa({"a": 1}, "aovivo"), "a")[2] > 0  # um toque ao vivo fica frio, não vermelho
    assert pintar_mapa({}, "hoje") == bytes(len(pintar_mapa({}, "hoje")))


def test_contagem_e_arquivo():
    c = Contagem()
    c._carregar()
    for _ in range(3):
        c.apertou("a")
    c.apertou("b")
    assert c.ler("hoje") == {"a": 3, "b": 1} == c.ler("sempre")
    assert c.ler("aovivo")["a"] > 2.9
    c.salvar()
    d = dados.contagem_teclas()
    assert d["sempre"] == {"a": 3, "b": 1} and d["hoje"] == {"a": 3, "b": 1}
    # dia novo: hoje zera, sempre continua
    dados.guardar_contagem({**d, "dia": "2000-01-01"})
    c2 = Contagem()
    c2._carregar()
    assert c2.ler("hoje") == {} and c2.ler("sempre") == {"a": 3, "b": 1}
    c2.zerar("sempre")
    c3 = Contagem()
    c3._carregar()
    assert c3.sempre == {}


def test_leitura_falhou_nao_sobrescreve():
    dados.guardar_contagem({"sempre": {"a": 50}, "dia": "2000-01-01", "hoje": {}})
    original = dados.contagem_teclas
    dados.contagem_teclas = lambda: None  # arquivo bloqueado por um instante (antivírus…)
    try:
        c = Contagem()
        c._carregar()
        c.apertou("b")
        c.salvar()
        assert c.erro
    finally:
        dados.contagem_teclas = original
    assert dados.contagem_teclas()["sempre"] == {"a": 50}  # a contagem salva continua lá


def test_validar():
    for modo in ("aovivo", "hoje", "sempre"):
        MapaDigitacao.validar(modo=modo, sensibilidade=3, cor="FF0000")
    try:
        MapaDigitacao.validar(modo="barras")
    except ValueError:
        pass
    else:
        raise AssertionError("modo da Música não pode valer no mapa")
    assert set(NOME_DO_INDICE.values()) >= {"space", "a", "enter"}


if __name__ == "__main__":
    test_nomes()
    test_cores()
    test_contagem_e_arquivo()
    test_leitura_falhou_nao_sobrescreve()
    test_validar()
    print("ok")
