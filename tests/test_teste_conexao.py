"""Falha de escrita no teste de conexão deve aparecer no relatório (sem abrir hardware).
Rodar: py tests/test_teste_conexao.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import teste_conexao as tc  # noqa: E402


class DevFalho:
    def open_path(self, c):
        pass

    def read(self, n, t=0):
        return []

    def write(self, d):
        return -1

    def error(self):
        return "aparelho sumiu"

    def close(self):
        pass


def _rodar(fn, capsys_lista):
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn()
    return buf.getvalue()


def test_falha_de_escrita_aparece():
    tc.hid.enumerate = lambda *a: [{"path": b"x", "interface_number": tc.mouse.INTERFACE, "usage_page": 0xFF02}]
    tc.hid.device = DevFalho
    tc.time.sleep = lambda s: None
    tc.N = 5
    for fn in (tc.testar_mouse, tc.testar_teclado):
        saida = _rodar(fn, None)
        assert "falhas de escrita: 5 (aparelho sumiu)" in saida, saida
        assert "(5 pedidos)" in saida, saida


if __name__ == "__main__":
    test_falha_de_escrita_aparece()
    print("ok")
