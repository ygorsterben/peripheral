"""Prévia do efeito do app: sem Ouvido órfão e sem vigia parando prévia renovada. Rodar: py tests/test_previa.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.api as m  # noqa: E402


class Falso:
    criados = []

    @staticmethod
    def validar(**kw):
        pass

    def __init__(self, **kw):
        self.parado = False
        Falso.criados.append(self)
        time.sleep(0.05)  # alarga a janela da corrida

    def parar(self):
        self.parado = True

    def ajustar(self, **kw):
        pass

    def quadro(self):
        return None


def _api():
    m.EFEITOS_APP["falso"] = Falso
    m.teclas_acesas = lambda q: {}
    Falso.criados.clear()
    a = m.Api.__new__(m.Api)
    a._previa = None
    a._trava_previa = threading.Lock()
    a._carteiro = type("C", (), {"ultimo_quadro": None})()
    return a


def test_criacao_simultanea():
    a = _api()
    ts = [threading.Thread(target=a.efeito_app_previa, args=("falso", {})) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(Falso.criados) == 1  # antes: um Ouvido órfão por chamada extra
    a._previa["quando"] = 0  # deixa o vigia encerrar


def test_vigia_com_previa_renovada():
    a = _api()
    p = a._previa = {"nome": "falso", "efeito": Falso(), "quando": time.monotonic() - 10}
    orig = a._trava_previa

    class Trava:  # renova a prévia na janela entre o while e o with
        def __enter__(s):
            p["quando"] = time.monotonic()
            return orig.__enter__()

        def __exit__(s, *e):
            return orig.__exit__(*e)

    a._trava_previa = Trava()
    th = threading.Thread(target=a._vigiar_previa, args=(p,), daemon=True)
    th.start()
    th.join(0.5)
    assert th.is_alive() and not p["efeito"].parado and a._previa is p  # segue vigiando
    p["quando"] = 0


if __name__ == "__main__":
    test_criacao_simultanea()
    test_vigia_com_previa_renovada()
    print("ok")
