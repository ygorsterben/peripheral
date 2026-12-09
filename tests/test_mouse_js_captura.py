"""Regressão: trocar de categoria no diálogo de função do mouse deve cancelar a captura de tecla
(senão a próxima tecla digitada em outro campo virava a escolha). Confere o código-fonte de app/ui/mouse.js."""
import re
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "app" / "ui" / "mouse.js").read_text(encoding="utf-8")


def test_troca_de_categoria_zera_captura():
    m = re.search(r'b\.addEventListener\("click", \(\) => \{\s*categoria = id;(.*?)\n    \}\);', JS, re.S)
    assert m and "capturando = false" in m.group(0).split("desenharFuncao();")[0]


def test_captura_so_na_categoria_tecla():
    assert re.search(r'if \(!capturando \|\| categoria !== "tecla"\) return;', JS)


if __name__ == "__main__":
    test_troca_de_categoria_zera_captura()
    test_captura_so_na_categoria_tecla()
    print("ok")
