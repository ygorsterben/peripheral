"""Regressão: trocar tecla/mídia para Macro não pode reaproveitar o valor antigo como índice de macro.
Rodar: py tests/test_teclas_js.py (precisa do node)"""
import json
import re
import subprocess
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "app" / "ui" / "teclas.js").read_text(encoding="utf-8")


def test_valor_macro():
    fn = re.search(r"function valorMacro\(f\) \{.*?\}\n", JS).group(0)
    casos = [({"tipo": "tecla", "valor": 4}, 0), ({"tipo": "midia", "valor": "E9"}, 0), (None, 0),
             ({"tipo": "macro", "valor": 4}, 4)]
    codigo = fn + f"console.log(JSON.stringify({json.dumps([c for c, _ in casos])}.map(valorMacro)))"
    saida = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, check=True).stdout
    assert json.loads(saida) == [e for _, e in casos]


if __name__ == "__main__":
    test_valor_macro()
    print("ok")
