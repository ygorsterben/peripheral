"""abrir() tenta o próximo caminho sem fio quando acordar() falha com checksum ruim ou OSError, e fecha o handle.
Rodar: py tests/test_teclado_abrir.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from perifericos import RespostaInvalida  # noqa: E402
from perifericos import teclado  # noqa: E402


class Dev:
    def __init__(self):
        self.fechado = False

    def open_path(self, p):
        pass

    def close(self):
        self.fechado = True


def _abrir(falha, monkeypatch=None):
    devs, acordados = [], []

    def enumerate_(vid, pid):
        if (vid, pid) == (teclado.VID_CABO, teclado.PID_CABO):
            return []
        return [{"usage_page": 0xFF02, "path": b"%d" % pid}]

    def novo():
        devs.append(Dev())
        return devs[-1]

    def acordar(self):
        acordados.append(self.conexao)
        if len(acordados) == 1:
            raise falha

    orig = (teclado.hid.enumerate, teclado.hid.device, teclado.TecladoSemFio.acordar)
    teclado.hid.enumerate, teclado.hid.device, teclado.TecladoSemFio.acordar = enumerate_, novo, acordar
    try:
        t = teclado.Teclado.abrir()
    finally:
        teclado.hid.enumerate, teclado.hid.device, teclado.TecladoSemFio.acordar = orig
    assert len(acordados) == 2 and devs[0].fechado and not devs[1].fechado
    assert t.conexao == acordados[1]


def test_resposta_invalida():
    _abrir(RespostaInvalida("checksum"))


def test_oserror():
    _abrir(OSError("sumiu"))


def test_open_path_falha_tenta_o_proximo():
    acordados = []

    class DevBloqueado(Dev):
        def open_path(self, p):
            if p == b"%d" % teclado.CAMINHOS_SEM_FIO[0][2]:
                raise OSError("acesso negado")

    def enumerate_(vid, pid):
        if (vid, pid) == (teclado.VID_CABO, teclado.PID_CABO):
            return []
        return [{"usage_page": 0xFF02, "path": b"%d" % pid}]

    orig = (teclado.hid.enumerate, teclado.hid.device, teclado.TecladoSemFio.acordar)
    teclado.hid.enumerate, teclado.hid.device = enumerate_, DevBloqueado
    teclado.TecladoSemFio.acordar = lambda self: acordados.append(self.conexao)
    try:
        t = teclado.Teclado.abrir()
    finally:
        teclado.hid.enumerate, teclado.hid.device, teclado.TecladoSemFio.acordar = orig
    assert t.conexao == teclado.CAMINHOS_SEM_FIO[1][0] and acordados == [t.conexao]


if __name__ == "__main__":
    test_resposta_invalida()
    test_oserror()
    test_open_path_falha_tenta_o_proximo()
    print("ok")
