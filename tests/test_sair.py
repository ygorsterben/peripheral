"""Sair não pode matar uma gravação em andamento: só o main espera (longo) pelo carteiro."""
import ast
from pathlib import Path

FONTE = Path(__file__).resolve().parents[1] / "app" / "__main__.py"


def _parar(no):
    return [c for c in ast.walk(no) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "parar"]


def test_sair_espera_carteiro_no_fim_do_main():
    main = next(n for n in ast.parse(FONTE.read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef) and n.name == "main")
    sair = next(n for n in ast.walk(main) if isinstance(n, ast.FunctionDef) and n.name == "sair")
    assert not _parar(sair)  # um join curto aqui deixava o processo morrer no meio da gravação
    esperas = [k.value.value for c in _parar(main) for k in c.keywords if k.arg == "esperar"]
    assert esperas and min(esperas) >= 60


if __name__ == "__main__":
    test_sair_espera_carteiro_no_fim_do_main()
    print("ok")
