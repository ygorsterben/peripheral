"""O apertar da roda de volume (índice 108) é trocável; a Fn continua travada. Rodar: py tests/test_roda.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from perifericos.teclado import INDICE_TECLA, montar_tabela_teclas  # noqa: E402


def test_roda_trocavel():
    i = INDICE_TECLA["roda"]
    assert i == 108
    assert montar_tabela_teclas({})[4 * i:4 * i + 4] == bytes.fromhex("0700001d")  # de fábrica
    # testado no teclado (2026-12-09, receptor): roda = A digitou "a"
    assert montar_tabela_teclas({"roda": bytes((0, 0, 0, 4))})[4 * i:4 * i + 4] == bytes((0, 0, 0, 4))
    for camada in ("fn", "fn2", "toque"):
        assert montar_tabela_teclas({"roda": bytes((0, 0, 0, 4))}, camada)[4 * i:4 * i + 4] == bytes((0, 0, 0, 4))
    try:
        montar_tabela_teclas({"fn": bytes(4)})
    except ValueError:
        pass
    else:
        raise AssertionError("a Fn tem que continuar travada")


def test_modo_do_girar():
    import app.api as api_m
    from perifericos import teclado as t_m

    class Falso(t_m.Teclado):  # Teclado de mentira: só o bloco
        bloco = bytearray(128)
        gravado = None

        def __init__(self):
            pass

        def ler_bloco(self):
            return bytearray(self.bloco)

        def gravar_bloco(self, b):
            Falso.gravado = bytes(b)
            self.bloco[:] = b

    f = Falso()
    f.bloco[26], f.bloco[126:128] = 1, t_m.MARCA_FIM
    f.alterar(roda_brilho=False)
    assert Falso.gravado[26] == 0 and Falso.gravado[:26] == bytes(26)  # só o byte 26 muda
    f.alterar(roda_brilho=True)
    assert Falso.gravado[26] == 1
    assert hasattr(api_m.Api, "teclado_roda")

    # barra de LED: cor nova passa antes por outro modo (o teclado só pega a cor ao regravar o modo)
    gravados = []
    Falso.gravar_bloco = lambda self, b: (gravados.append(bytes(b)), self.bloco.__setitem__(slice(None), b))
    f.bloco[28:32] = bytes([5, 0, 3, 2])
    f.alterar(barra={"cor": 4})
    assert [g[28:30] for g in gravados] == [bytes([0, 4]), bytes([5, 4])]
    gravados.clear()
    f.alterar(barra={"brilho": 9})
    assert len(gravados) == 1 and gravados[0][30] == 9
    for nome, ruim in (("modo", 6), ("cor", 7), ("brilho", 10), ("velocidade", 9)):
        try:
            f.alterar(barra={nome: ruim})
        except ValueError:
            pass
        else:
            raise AssertionError(f"{nome} {ruim} devia ser recusado")
    assert api_m.Api.teclado_barra(object.__new__(api_m.Api), "cor", 7)["ok"] is False


def test_tela():
    raiz = Path(__file__).resolve().parents[1] / "app" / "ui"
    teclas, app = (raiz / "teclas.js").read_text(encoding="utf-8"), (raiz / "app.js").read_text(encoding="utf-8")
    assert 'const TRAVADAS = ["fn"]' in teclas
    assert 'desenharTeclado($("teclado-teclas"), 33, true, true)' in teclas
    assert 'roda.dataset.nome = "roda"' in app


if __name__ == "__main__":
    test_roda_trocavel()
    test_modo_do_girar()
    test_tela()
    print("ok")
