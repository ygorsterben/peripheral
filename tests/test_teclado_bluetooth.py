"""A cor ao vivo deve ser recusada em qualquer Bluetooth ("bluetooth 3.0"/"bluetooth 5.0"), sem enviar pacotes.
Rodar: py tests/test_teclado_bluetooth.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from perifericos import ErroPeriferico  # noqa: E402
from perifericos.teclado import TecladoSemFio  # noqa: E402


class DevFalso:
    def __init__(self):
        self.escritas = []

    def write(self, p):
        self.escritas.append(p)
        return len(p)


def test_quadro_ao_vivo_recusado_no_bluetooth():
    for nome in ("bluetooth 3.0", "bluetooth 5.0"):
        dev = DevFalso()
        t = TecladoSemFio(dev, nome)
        try:
            t._quadro_ao_vivo(bytes(378))
        except ErroPeriferico as e:
            assert "Bluetooth" in str(e)
        else:
            raise AssertionError(f"{nome}: devia recusar")
        assert dev.escritas == []


if __name__ == "__main__":
    test_quadro_ao_vivo_recusado_no_bluetooth()
    print("ok")
