"""Gravações do app não podem truncar o arquivo se falharem no meio. Rodar: py tests/test_gravacao_atomica.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import dados  # noqa: E402


def test_falha_na_gravacao_preserva_arquivo():
    with tempfile.TemporaryDirectory() as d:
        pasta = Path(d)
        with mock.patch.object(dados, "PASTA_DADOS", pasta), \
                mock.patch.object(dados, "ARQUIVO_MACROS", pasta / "m.json"):
            dados.guardar_macros([{"nome": "a", "eventos": []}])
            with mock.patch("os.replace", side_effect=OSError("queda")):
                try:
                    dados.guardar_macros([{"nome": "b", "eventos": []}])
                except OSError:
                    pass
            assert dados.macros_guardadas() == [{"nome": "a", "eventos": []}]


if __name__ == "__main__":
    test_falha_na_gravacao_preserva_arquivo()
    print("ok")
