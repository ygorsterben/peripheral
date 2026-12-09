"""copia_no_pc: falhar a cópia no PC depois de gravar no aparelho só avisa no registro, não vira erro da operação.
Rodar: py tests/test_copia_no_pc.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.api as m  # noqa: E402

avisos = []
orig = m.registrar
m.registrar = avisos.append
try:
    def guardar_travado(*_):
        raise PermissionError("antivírus segurando o arquivo")
    m.copia_no_pc(guardar_travado, {"a": 1})  # não pode levantar
    gravou = []
    m.copia_no_pc(gravou.append, "ok")
finally:
    m.registrar = orig
assert len(avisos) == 1 and "guardar_travado" in avisos[0], avisos
assert gravou == ["ok"]
print("ok")
