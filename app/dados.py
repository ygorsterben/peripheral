r"""Cópias no PC (%APPDATA%\GerenciadorPerifericos): o que os aparelhos não devolvem e o app precisa lembrar.
Toda gravação é atômica (gravar_atomico)."""
import json
import os
import time
from pathlib import Path

from perifericos.teclado import cores_atuais

PASTA_DADOS = Path(os.environ.get("APPDATA", Path.home())) / "GerenciadorPerifericos"
# Cópia das cores dos efeitos do teclado (o teclado não as devolve). Na primeira vez, importa as do software oficial.
ARQUIVO_CORES = PASTA_DADOS / "teclado_cores.bin"


def gravar_atomico(caminho, dados):
    """Grava em .tmp e troca: queda no meio não trunca o arquivo (leitores tratam truncado como vazio e apagariam dados)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    with open(temporario, "wb") as f:
        f.write(dados.encode("utf-8") if isinstance(dados, str) else bytes(dados))
        f.flush()
        os.fsync(f.fileno())  # o conteúdo está no disco antes da troca
    for tentativa in range(5):
        try:
            os.replace(temporario, caminho)
            return
        except PermissionError:  # Windows: outro processo segurando o destino
            if tentativa == 4:
                raise
            time.sleep(0.05)


def cores_teclado():
    try:
        dados = ARQUIVO_CORES.read_bytes()
        if len(dados) == 512:
            return dados
    except OSError:
        pass
    dados = cores_atuais()
    guardar_cores_teclado(dados)
    return dados


# Luz por tecla: o teclado não devolve as cores, então o app guarda a própria cópia {tecla: "RRGGBB"}.
# Padrão = o desenho que estava no teclado do usuário (capturas/teclado_selfdefine_dongle.pcap).
ARQUIVO_POR_TECLA = PASTA_DADOS / "teclado_por_tecla.json"
POR_TECLA_PADRAO = {**{k: "FFFFFF" for k in ("q", "w", "e", "r", "a", "s", "d", "f", "left", "up", "down", "right")},
                    "f1": "00FF00"}


def cores_por_tecla():
    try:
        dados = json.loads(ARQUIVO_POR_TECLA.read_text(encoding="utf-8"))
        if isinstance(dados, dict):
            return dados
    except (OSError, ValueError):
        pass
    return dict(POR_TECLA_PADRAO)


def guardar_cores_por_tecla(cores):
    gravar_atomico(ARQUIVO_POR_TECLA, json.dumps(cores, ensure_ascii=False, indent=1))


# Teclas trocadas: o teclado não devolve a tabela, então o app guarda {tecla: função} (vazio = tudo padrão).
ARQUIVO_TECLAS = PASTA_DADOS / "teclado_teclas.json"


def teclas_trocadas():
    try:
        dados = json.loads(ARQUIVO_TECLAS.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def guardar_teclas_trocadas(trocas):
    gravar_atomico(ARQUIVO_TECLAS, json.dumps(trocas, ensure_ascii=False, indent=1))


# Macros do teclado: o aparelho não devolve, então o app guarda a lista [{"nome", "eventos": [[solta, ms, tecla], ...]}].
# A posição na lista é o número da macro que a tecla aponta (`03 01 01 IDX`).
ARQUIVO_MACROS = PASTA_DADOS / "teclado_macros.json"


def macros_guardadas():
    try:
        dados = json.loads(ARQUIVO_MACROS.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except (OSError, ValueError):
        return []


def guardar_macros(macros):
    gravar_atomico(ARQUIVO_MACROS, json.dumps(macros, ensure_ascii=False, indent=1))


# Macros do mouse: uma por botão e o mouse também não devolve → {"índice do botão": [[solta, ms, tecla], ...]}.
ARQUIVO_MACROS_MOUSE = PASTA_DADOS / "mouse_macros.json"


def macros_mouse():
    try:
        dados = json.loads(ARQUIVO_MACROS_MOUSE.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def macros_mouse_estrito():
    """Como macros_mouse, mas recusa (ValueError) se o arquivo existe e não dá para ler: regravar apagaria as outras macros."""
    try:
        dados = json.loads(ARQUIVO_MACROS_MOUSE.read_text(encoding="utf-8"))
        if not isinstance(dados, dict):
            raise ValueError("conteúdo inesperado")
        return dados
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise ValueError(f"não consegui ler {ARQUIVO_MACROS_MOUSE} ({e}); feche o que o usa ou apague/conserte o arquivo "
                         "e grave de novo") from e


def guardar_macro_mouse(indice, eventos):
    macros = macros_mouse_estrito()
    macros[str(indice)] = eventos
    gravar_atomico(ARQUIVO_MACROS_MOUSE, json.dumps(macros, indent=1))


def guardar_cores_teclado(dados):
    gravar_atomico(ARQUIVO_CORES, bytes(dados))
