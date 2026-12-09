"""Roda tests/test_app_iniciar.js (precisa de node)."""
import shutil
import subprocess
from pathlib import Path


def test_iniciar_tenta_de_novo():
    r = subprocess.run([shutil.which("node"), str(Path(__file__).with_suffix(".js"))], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


if __name__ == "__main__":
    test_iniciar_tenta_de_novo()
    print("ok")
