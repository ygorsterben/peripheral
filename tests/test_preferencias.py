"""salvar_preferencia: concorrência não perde chaves e a gravação é atômica. Rodar: py tests/test_preferencias.py"""
__import__("_isolado")  # antes do app: os testes gravam numa pasta temporária, não no %APPDATA%
import os, sys, tempfile, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app.api as m

api = object.__new__(m.Api)
for rodada in range(5):
    m.ARQUIVO_PREFERENCIAS = Path(tempfile.mkdtemp()) / "preferencias.json"
    ts = [threading.Thread(target=api.salvar_preferencia, args=(f"k{i}", i)) for i in range(40)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(api.preferencias()) == 40, api.preferencias()
    assert not m.ARQUIVO_PREFERENCIAS.with_suffix(".tmp").exists()
# falha na troca: o arquivo antigo continua intacto
orig = os.replace
os.replace = lambda *a: (_ for _ in ()).throw(OSError("queda"))
try:
    api.salvar_preferencia("novo", 1)
except OSError:
    pass
os.replace = orig
assert len(api.preferencias()) == 40 and "novo" not in api.preferencias()
print("ok")
