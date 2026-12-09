"""Confere a codificação de disparo e macro do mouse contra os pacotes reais do software oficial (capturas/mouse_*).
Rodar: py -m pytest tests  (ou py tests/test_mouse_funcoes.py)"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from perifericos.mouse import botao_disparo, botao_macro, ler_funcao, montar_funcao, montar_macro  # noqa: E402


def test_disparo():
    assert botao_disparo(0x32, 3) == bytes.fromhex("303203")  # Triple Fire (mouse_triple_fire.pcap)
    assert montar_funcao("disparo", 100, vezes=2) == bytes.fromhex("306402")  # mouse_disparo.pcap
    assert ler_funcao(bytes.fromhex("306402")) == {"tipo": "disparo", "intervalo": 100, "vezes": 2}


def test_botao_macro():
    assert botao_macro(3, "vezes", 2) == bytes.fromhex("902302")  # mouse_macro_ab_2vezes.pcap
    assert botao_macro(3, "segurar") == bytes.fromhex("901300")  # mouse_macro_modos.pcap
    assert botao_macro(3, "ate_apertar") == bytes.fromhex("904300")
    assert botao_macro(4, "vezes", 1) == bytes.fromhex("902401")  # mouse_macro_duas.pcap
    assert ler_funcao(bytes.fromhex("904300")) == {"tipo": "macro", "modo": "ate_apertar", "vezes": 0, "macro": 3}


def test_conteudo_macro():
    ab = [(False, 0x8C, 0x04), (True, 0x281, 0x04), (False, 0x3E, 0x05), (True, 1, 0x05)]
    assert montar_macro(3, ab) == [bytes.fromhex(
        "0800011103308c0004b0810204303e0005b00100050000000000000000000023")]
    assert montar_macro(4, [(False, 0x3F, 0x06), (True, 1, 0x06)]) == [bytes.fromhex(
        "0800010904303f0006b001000600000000000000000000000000000000000030")]


def test_macro_em_pedacos():
    # macro_abc.pcap: 33 bytes → pedaço 0/2 com 27 bytes (0x1b) e 1/2 com 6
    p = montar_macro(3, [(i % 2 == 1, 10, 4 + i // 2) for i in range(8)])
    assert [x[:4].hex() for x in p] == ["0800021b", "08001206"]
    assert all(x[31] == sum(x[4:31]) & 0xFF for x in p)


def test_indice_invalido_recusado():
    from perifericos.mouse import Mouse

    class Falso(Mouse):
        def __init__(self):
            pass

        def botoes(self):
            return [bytes(3)] * 6

        def escrever(self, p):
            raise AssertionError("não devia escrever")

    for i in (-6, -1, 0, 6):  # -6 seria o clique esquerdo travado por índice negativo
        try:
            Falso().gravar_botao(i, b"\x60\x00\x00")
        except ValueError:
            continue
        raise AssertionError(f"índice {i} aceito")


def test_macros_ilegiveis_nao_sao_sobrescritas():
    import json
    import tempfile
    from unittest import mock

    from app import dados

    with tempfile.TemporaryDirectory() as d, mock.patch.object(dados, "PASTA_DADOS", Path(d)), \
            mock.patch.object(dados, "ARQUIVO_MACROS_MOUSE", Path(d) / "mouse_macros.json"):
        arq = dados.ARQUIVO_MACROS_MOUSE
        dados.guardar_macro_mouse(1, [[False, 0, 4]])  # sem arquivo: cria
        dados.guardar_macro_mouse(2, [[False, 0, 5]])
        assert set(json.loads(arq.read_text())) == {"1", "2"}

        def recusa():
            for f in (dados.macros_mouse_estrito, lambda: dados.guardar_macro_mouse(3, [])):
                try:
                    f()
                except ValueError as e:
                    assert "mouse_macros.json" in str(e)
                    continue
                raise AssertionError("aceitou arquivo ilegível")

        arq.write_text('{"1": [[fal', encoding="utf-8")  # JSON truncado
        recusa()
        assert arq.read_text() == '{"1": [[fal'
        arq.write_text('{"1": []}', encoding="utf-8")  # leitura bloqueada (antivírus)
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("antivírus")):
            recusa()
        assert arq.read_text() == '{"1": []}'

def test_tabela_sem_ativo_mantem_nivel_do_mouse():
    from app.api import Api

    chamadas = []

    class Mouse_:
        def gravar_dpi(self, dpis, ativo, niveis):
            chamadas.append(ativo)

        def cores(self):
            return []

    class Carteiro_:
        def executar(self, _nome, f):
            f(Mouse_())

    Api(Carteiro_()).mouse_tabela([800] * 6, 6, None, [])
    assert chamadas == [None]


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
    print("ok")
