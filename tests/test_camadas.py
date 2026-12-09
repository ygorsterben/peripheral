"""Camadas de teclas (Fn, FN2, toque): páginas certas, só as que mudaram, tecla FN2 e tempo da Tap.
Rodar: py tests/test_camadas.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.api as api_m  # noqa: E402
from app.dados import camadas_trocadas, teclas_trocadas  # noqa: E402
from perifericos.teclado import (ENTRADA_FN2, IDX_TOQUE, INDICE_TECLA, MARCA_FIM, TABELA_VAZIA,  # noqa: E402
                                 TECLAS_FN_PADRAO, TECLAS_PADRAO, TecladoSemFio, Teclado)


class Falso(Teclado):
    def __init__(self):
        self.bloco = bytearray(126) + bytearray(MARCA_FIM)
        self.paginas = []

    def _ler_bloco(self):
        return bytes(self.bloco)

    def gravar_bloco(self, b):
        self.bloco = bytearray(b)

    def gravar_teclas(self, tabela, camada="normal"):
        self.paginas.append((camada, bytes(tabela)))

    def gravar_macros(self, bloco):
        self.paginas.append(("macros", bytes(bloco)))


class Carteiro:
    def __init__(self, t):
        self.t = t

    def executar(self, aparelho, operacao, limite=None):
        operacao(self.t)
        return {"ok": True}


def entrada(tabela, nome):
    i = INDICE_TECLA[nome]
    return tabela[4 * i:4 * i + 4]


def api_com(t):
    a = api_m.Api.__new__(api_m.Api)
    a._carteiro = Carteiro(t)
    return a


def test_fn_e_fn2_e_toque():
    t = Falso()
    a = api_com(t)
    r = a.teclado_teclas({"ralt": {"tipo": "fn2"}}, [], {
        "fn": {"j": {"tipo": "tecla", "valor": 0x05}},
        "fn2": {"k": {"tipo": "desativar"}},
        "toque": {"caps": {"tipo": "tecla", "valor": 0x29}}}, 30)
    assert r["ok"], r
    pags = dict(t.paginas)
    assert [c for c, _ in t.paginas] == ["normal", "fn", "fn2", "toque"]
    assert entrada(pags["normal"], "ralt") == ENTRADA_FN2
    assert entrada(pags["fn"], "ralt") == ENTRADA_FN2 and entrada(pags["fn2"], "ralt") == ENTRADA_FN2
    assert entrada(pags["toque"], "ralt") == bytes(4)  # a tecla FN2 não entra no toque
    assert entrada(pags["fn"], "j") == bytes([0, 0, 0, 5])
    assert entrada(pags["fn"], "f10") == entrada(TECLAS_FN_PADRAO.read_bytes(), "f10")  # resto da Fn = fábrica
    assert entrada(pags["toque"], "caps") == bytes([0, 0, 0, 0x29])
    assert pags["fn2"][-4:] == pags["toque"][-4:] == MARCA_FIM.rjust(4, b"\0")
    assert t.bloco[IDX_TOQUE] == 30
    salvo = camadas_trocadas()
    assert salvo["tempo_toque"] == 30 and "j" in salvo["fn"] and teclas_trocadas() == {"ralt": {"tipo": "fn2"}}


def test_so_grava_paginas_que_mudaram_e_desliga_tap():
    t = Falso()
    a = api_com(t)
    a.teclado_teclas({"ralt": {"tipo": "fn2"}}, [], {"fn": {"j": {"tipo": "tecla", "valor": 5}}, "fn2": {},
                                                    "toque": {"caps": {"tipo": "tecla", "valor": 0x29}}}, 50)
    t.paginas.clear()
    a.teclado_teclas({"ralt": {"tipo": "fn2"}}, [], {"fn": {"j": {"tipo": "tecla", "valor": 5}}, "fn2": {}, "toque": {}}, 50)
    assert [c for c, _ in t.paginas] == ["normal", "toque"]  # Fn e FN2 iguais à cópia: não regrava
    assert dict(t.paginas)["toque"] == TABELA_VAZIA and t.bloco[IDX_TOQUE] == 0  # sem trocas no toque: Tap desligada
    t.paginas.clear()
    a.teclado_teclas({}, [], {"fn": {}, "fn2": {}, "toque": {}})  # tirou a tecla FN2: Fn e FN2 voltam à fábrica
    pags = dict(t.paginas)
    assert pags["fn"] == TECLAS_FN_PADRAO.read_bytes() and pags["fn2"] == TABELA_VAZIA
    assert pags["normal"] == TECLAS_PADRAO.read_bytes()


def test_tap_de_fora_e_copia_ausente():
    from app.dados import ARQUIVO_CAMADAS, ARQUIVO_TECLAS
    ARQUIVO_CAMADAS.unlink(missing_ok=True)
    ARQUIVO_TECLAS.unlink(missing_ok=True)
    t = Falso()
    t.bloco[IDX_TOQUE] = 111  # ligada pelo software oficial
    api_com(t).teclado_teclas({}, [], {"fn": {}, "fn2": {}, "toque": {}})
    assert [c for c, _ in t.paginas] == ["normal", "fn", "fn2", "toque"]  # sem cópia no PC: grava tudo
    assert t.bloco[IDX_TOQUE] == 111  # o app não ligou a Tap, então não desliga
    t.paginas.clear()
    api_com(t).teclado_teclas({"j": {"tipo": "desativar"}}, [], {"fn": {}, "fn2": {}, "toque": {}})
    assert [c for c, _ in t.paginas] == ["normal"] and t.bloco[IDX_TOQUE] == 111  # com cópia: idem


def test_falha_no_meio_e_copia_estragada():
    from app.dados import ARQUIVO_CAMADAS
    t = Falso()
    a = api_com(t)
    a.teclado_teclas({}, [], {"fn": {"j": {"tipo": "tecla", "valor": 5}}, "fn2": {}, "toque": {}})
    gravar = t.gravar_teclas
    def falha(tabela, camada="normal"):
        if camada == "fn":
            raise OSError("pacote perdido")
        gravar(tabela, camada)
    t.gravar_teclas = falha
    try:
        a.teclado_teclas({}, [], {"fn": {}, "fn2": {}, "toque": {}})
    except OSError:
        pass
    t.gravar_teclas = gravar
    assert camadas_trocadas()["fn"] == {"j": {"tipo": "tecla", "valor": 5}}  # a tela ainda mostra as trocas de antes
    t.paginas.clear()
    a.teclado_teclas({}, [], {"fn": {}, "fn2": {}, "toque": {}})
    assert [c for c, _ in t.paginas] == ["normal", "fn", "fn2", "toque"]  # falhou antes: regrava tudo
    ARQUIVO_CAMADAS.write_text("{trunc", encoding="utf-8")
    t.paginas.clear()
    a.teclado_teclas({}, [], {"fn": {}, "fn2": {}, "toque": {}})
    assert len(t.paginas) == 4  # cópia estragada: idem
    assert "incerto" not in camadas_trocadas()  # gravou até o fim: cópia volta a valer


def test_recusa():
    a = api_com(Falso())
    assert not a.teclado_teclas({}, [], {"fn": {"j": {"tipo": "fn2"}}})["ok"]  # FN2 só na camada normal
    assert not a.teclado_teclas({}, [], {"toque": {"j": {"tipo": "desativar"}}}, 200)["ok"]
    assert not a.teclado_teclas({}, [], {"fn": {"fn": {"tipo": "desativar"}}})["ok"]  # Fn travada


def test_compatibilidade_sem_camadas():
    t = Falso()
    assert api_com(t).teclado_teclas({"j": {"tipo": "desativar"}}, [])["ok"]
    assert [c for c, _ in t.paginas] == ["normal"] and t.bloco[IDX_TOQUE] == 0


def test_pacote_do_receptor_leva_a_pagina():
    p = TecladoSemFio._pacote(0x01, 0x25, 0, bytes(14), 1)
    assert p[4] == 0x1E and p[19] == sum(p[:19]) & 0xFF
    assert TecladoSemFio._pacote(0x01, 0x25, 0, bytes(14))[4] == 0x0E


if __name__ == "__main__":
    test_fn_e_fn2_e_toque()
    test_so_grava_paginas_que_mudaram_e_desliga_tap()
    test_tap_de_fora_e_copia_ausente()
    test_falha_no_meio_e_copia_estragada()
    test_recusa()
    test_compatibilidade_sem_camadas()
    test_pacote_do_receptor_leva_a_pagina()
    print("ok")
