"""app_aberto() enxerga o mutex da instância única (tools/teste_conexao.py recusa rodar com o app aberto).
Rodar: py tests/test_instancia.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import sistema  # noqa: E402


def test_app_aberto():
    if sistema.app_aberto():
        return  # app real aberto: nada a simular
    h = sistema._k32.CreateMutexW(None, False, sistema.NOME_MUTEX)
    try:
        assert sistema.app_aberto()
    finally:
        sistema._k32.CloseHandle(h)
    assert not sistema.app_aberto()


if __name__ == "__main__":
    test_app_aberto()
    print("ok")
