"""Brilho de fábrica (9) não pode voltar para o teclado: apaga a luz. Rodar: py tests/test_brilho_faixa.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.api as api_m  # noqa: E402
from app.servico import faixa_luz  # noqa: E402


def test_faixa():
    assert [faixa_luz(v) for v in (0, 4, 5, 9)] == [0, 4, None, None]
    assert faixa_luz(9, 4) == 4


def test_api_recusa_brilho_9():
    api = api_m.Api.__new__(api_m.Api)
    api._sem_efeito_app = lambda: (_ for _ in ()).throw(AssertionError("não devia chegar aqui"))
    r = api.teclado_luz(13, 9, 3, True, "FFFFFF")
    assert r["ok"] is False and "0 a 4" in r["erro"]


def test_api_recusa_efeito_que_o_firmware_nao_tem():
    api = api_m.Api.__new__(api_m.Api)
    for hw in (9, 14, 18):
        assert api.teclado_luz(hw, 2, 2, False, "FF0000")["ok"] is False


if __name__ == "__main__":
    test_api_recusa_efeito_que_o_firmware_nao_tem()
    test_faixa()
    test_api_recusa_brilho_9()
    print("ok")
