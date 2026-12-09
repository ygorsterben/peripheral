"""PowerShell preso não pode travar o início do app: criar_atalho_area_de_trabalho tem timeout e devolve False."""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import sistema  # noqa: E402


def test_atalho_timeout(monkeypatch=None):
    visto = {}

    def falso(*a, **k):
        visto.update(k)
        raise subprocess.TimeoutExpired("powershell", k.get("timeout"))

    original = subprocess.run
    subprocess.run = falso
    try:
        assert sistema.criar_atalho_area_de_trabalho() is False
    finally:
        subprocess.run = original
    assert visto.get("timeout")


if __name__ == "__main__":
    test_atalho_timeout()
    print("ok")
