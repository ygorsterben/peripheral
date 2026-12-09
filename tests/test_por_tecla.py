"""Limpar a luz por tecla ({}) deve apagar, não regravar a cópia guardada. Rodar: py tests/test_por_tecla.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.api as m  # noqa: E402


def _chamar(cores):
    gravado, guardado = [], []
    m.cores_por_tecla = lambda: {"1": "FF0000"}  # cópia antiga
    m.guardar_cores_por_tecla = guardado.append
    api = m.Api.__new__(m.Api)
    api._sem_efeito_app = lambda: None

    class Carteiro:
        def executar(self, _, f, limite=0):
            class T:
                aplicar_por_tecla = staticmethod(gravado.append)
            f(T)
    api._carteiro = Carteiro()
    api.teclado_por_tecla(cores)
    return gravado, guardado


def test_vazio_apaga():
    assert _chamar({}) == ([{}], [{}])


def test_none_usa_copia():
    assert _chamar(None) == ([{"1": "FF0000"}], [{"1": "FF0000"}])


if __name__ == "__main__":
    test_vazio_apaga()
    test_none_usa_copia()
    print("ok")
