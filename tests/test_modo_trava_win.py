"""Modo Windows/Mac (bloco[27]) e trava da Win (bloco[15]): só esses bytes mudam. Rodar: py tests/test_modo_trava_win.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from perifericos.teclado import IDX_MODO_MAC, IDX_TRAVA_WIN, MARCA_FIM, Teclado  # noqa: E402


class Falso(Teclado):
    def __init__(self):
        self.bloco = bytearray(range(126)) + bytearray(MARCA_FIM)
        self.bloco[IDX_MODO_MAC] = self.bloco[IDX_TRAVA_WIN] = 0
        self.gravados = []

    def _ler_bloco(self):
        return bytes(self.bloco)

    def gravar_bloco(self, b):
        self.gravados.append(bytes(b))
        self.bloco = bytearray(b)

    def gravar_cores(self, cores):
        raise AssertionError("trocar modo/trava não manda o bloco de cores")


def test_so_o_byte_pedido_muda():
    t = Falso()
    antes = bytes(t.bloco)
    t.alterar(modo_mac=True)
    assert [i for i in range(128) if t.bloco[i] != antes[i]] == [IDX_MODO_MAC] and t.bloco[IDX_MODO_MAC] == 1
    t.alterar(trava_win=True)
    assert t.bloco[IDX_TRAVA_WIN] == 1
    t.alterar(modo_mac=False, trava_win=False)
    assert bytes(t.bloco) == antes


def test_estado_le_os_bytes():
    from app.servico import Carteiro
    import inspect
    fonte = inspect.getsource(Carteiro)
    assert '"modo_mac"' in fonte and '"trava_win"' in fonte


if __name__ == "__main__":
    test_so_o_byte_pedido_muda()
    test_estado_le_os_bytes()
    print("ok")
