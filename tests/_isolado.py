"""Importar antes do app: os testes gravam numa pasta temporária, nunca no %APPDATA% de verdade
(registro.txt, estado.json, macros e preferências do usuário)."""
import os
import tempfile

os.environ["APPDATA"] = tempfile.mkdtemp(prefix="perifericos_teste_")
