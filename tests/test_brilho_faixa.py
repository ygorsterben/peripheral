"""Brilho vai de 0 a 9 (fábrica = 9), velocidade de 0 a 4. Rodar: py tests/test_brilho_faixa.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.api as api_m  # noqa: E402
from app.servico import faixa_luz  # noqa: E402


def test_faixa():
    assert [faixa_luz(v, None, 9) for v in (0, 4, 9, 10)] == [0, 4, 9, None]
    assert faixa_luz(10, 9, 9) == 9
    assert [faixa_luz(v) for v in (0, 4, 5)] == [0, 4, None]  # velocidade


def test_api_faixas():
    api = api_m.Api.__new__(api_m.Api)
    api._sem_efeito_app = lambda: (_ for _ in ()).throw(AssertionError("chegou na gravação"))
    for b, v in ((10, 3), (-1, 3), (9, 5)):
        r = api.teclado_luz(13, b, v, True, "FFFFFF")
        assert r["ok"] is False and "0 a 9" in r["erro"]
    try:  # brilho 9 e velocidade 4 passam da validação (e param no stub)
        api.teclado_luz(13, 9, 4, True, "FFFFFF")
        raise SystemExit("devia aceitar brilho 9")
    except AssertionError as e:
        assert "chegou na gravação" in str(e)


def test_api_recusa_efeito_que_o_firmware_nao_tem():
    api = api_m.Api.__new__(api_m.Api)
    for hw in (9, 14, 18):
        assert api.teclado_luz(hw, 2, 2, False, "FF0000")["ok"] is False


if __name__ == "__main__":
    test_api_recusa_efeito_que_o_firmware_nao_tem()
    test_faixa()
    test_api_faixas()
    print("ok")
