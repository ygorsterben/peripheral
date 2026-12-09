"""Regressão: a chave de cache da prévia deve incluir por_tecla no efeito Self-define (21)."""
import re
from pathlib import Path

js = (Path(__file__).resolve().parent.parent / "app/ui/teclado.js").read_text(encoding="utf-8")
m = re.search(r"const chave = `([^`]*)`;", js)
assert m, "chave da prévia não encontrada"
assert "teclado.por_tecla" in m.group(1), "chave da prévia ignora por_tecla"
print("ok")
