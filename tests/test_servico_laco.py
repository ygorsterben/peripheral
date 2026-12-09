"""Exceção inesperada na leitura periódica não pode matar a thread do carteiro (vira aviso)."""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.servico import Carteiro  # noqa: E402


class Curto:
    conexao = "dongle"

    def info(self):
        return b"\0" * 5  # info[9] -> IndexError

    def dpi(self):
        return type("T", (), {"dpis": [], "niveis": 0, "ativo": 0})()

    def polling(self):
        return 1000

    def cores(self):
        return []

    def sono_min(self):
        return 1

    def botoes(self):
        return []

    def fechar(self):
        pass


def test_leitura_com_erro_inesperado_vira_aviso():
    c = Carteiro()
    c._salvar = lambda: None
    c._mouse = Curto()
    c._ler_mouse()
    assert c.estado["mouse"]["conectado"] is False
    assert "IndexError" in c.estado["mouse"]["aviso"]


if __name__ == "__main__":
    test_leitura_com_erro_inesperado_vira_aviso()
    print("ok")
