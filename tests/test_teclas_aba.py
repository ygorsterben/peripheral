"""Regressão: voltar à aba Teclas não pode descartar trocas/macros ainda não gravadas.
Teste de texto (não há motor JS nos testes): confere que o clique da aba só chama abrirTeclas() sem edições pendentes."""
import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "app" / "ui" / "teclas.js"


def test_aba_teclas_nao_descarta_edicoes():
    src = JS.read_text(encoding="utf-8")
    linha = next(l for l in src.splitlines() if re.search(r'dataset\.aba === "teclas".*abrirTeclas\(\)', l))
    assert "iguais(trocas, trocasSalvas)" in linha and "iguais(macros, macrosSalvas)" in linha


if __name__ == "__main__":
    test_aba_teclas_nao_descarta_edicoes()
    print("ok")
