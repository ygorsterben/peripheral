"""Regressão: ao gravar, 'salvo' deve ser o que foi enviado, não o estado atual (editável durante a espera)."""
import pathlib

src = (pathlib.Path(__file__).parent.parent / "app/ui/teclas.js").read_text(encoding="utf-8")
assert "teclado_teclas(enviadoT.normal, enviadoM," in src
assert "todasSalvas = enviadoT;" in src and "tempoSalvo = enviadoTempo;" in src
assert "todasSalvas = enviadoT;" in src and "macrosSalvas = enviadoM;" in src
assert "Salvas = JSON.parse(JSON.stringify(trocas))" not in src
print("ok")
