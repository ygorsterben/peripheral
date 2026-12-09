"""Inicia o Gerenciador de Periféricos: janela (pywebview) + ícone na bandeja (pystray) + carteiro (aparelhos).

Uso:  py -m app            (a partir da pasta do projeto)
Fechar a janela só a esconde: o app continua na bandeja. "Sair" no menu da bandeja encerra.
"""
import sys
import threading
from pathlib import Path

import pystray
import webview

from . import NOME, VERSAO
from .api import Api
from .icone import imagem_icone
from .servico import Carteiro
from .sistema import (criar_atalho_area_de_trabalho, definir_identidade, definir_inicio_com_windows, gerar_icone,
                      inicia_com_windows, instancia_unica, primeira_vez, registrar)


def pasta_ui():
    """Pasta da interface, também dentro do .exe do PyInstaller (sys._MEIPASS)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "app" / "ui"


def main():
    no_inicio = "--bandeja" in sys.argv  # iniciado com o Windows: só o ícone, sem abrir a janela
    pedido = {"mostrar": None, "pendente": False}  # outra instância pode pedir a janela antes de ela existir

    def ao_pedir_janela():
        if pedido["mostrar"]:
            pedido["mostrar"]()
        else:
            pedido["pendente"] = True

    if not instancia_unica(ao_pedir_janela):
        return  # já estava aberto: a outra instância mostra a janela
    sys.excepthook = lambda tipo, valor, tb: registrar(f"ERRO {tipo.__name__}: {valor}")
    threading.excepthook = lambda a: registrar(f"ERRO na thread {a.thread.name}: {a.exc_type.__name__}: {a.exc_value}")
    registrar(f"{NOME} {VERSAO} iniciado{' (bandeja)' if no_inicio else ''}")
    definir_identidade()  # antes de criar janelas: a barra de tarefas mostra o app com o próprio ícone
    icone_janela = gerar_icone(imagem_icone(256), [imagem_icone(t) for t in (16, 24, 32, 48, 64, 128)])
    try:
        api_prefs = Api(None)
        primeira_vez(api_prefs.preferencias(), api_prefs.salvar_preferencia)
    except OSError as e:
        registrar(f"primeira execução: {e}")

    carteiro = Carteiro()
    carteiro.start()
    saindo = {"sim": False}
    api = Api(carteiro)
    efeito_salvo = api.preferencias().get("efeito_app")
    if isinstance(efeito_salvo, dict) and efeito_salvo.get("nome"):  # o efeito do app que estava ligado volta
        threading.Thread(target=lambda: carteiro.ligar_efeito(efeito_salvo["nome"], efeito_salvo.get("opcoes") or {}),
                         daemon=True).start()

    janela = webview.create_window(
        f"{NOME} — beta {VERSAO}", url=str(pasta_ui() / "index.html"), js_api=api,
        width=1180, height=820, min_size=(1000, 700), background_color="#333C42",
        hidden=no_inicio and not pedido["pendente"])

    def ao_fechar():
        if saindo["sim"]:
            return True
        janela.hide()  # fica na bandeja
        return False

    janela.events.closing += ao_fechar

    def mostrar_janela(icone=None, item=None):
        janela.show()
        janela.restore()

    pedido["mostrar"] = mostrar_janela
    if pedido["pendente"] and no_inicio:  # pedido chegou entre criar a janela e aqui
        threading.Thread(target=mostrar_janela, daemon=True).start()

    def sair(icone, item):
        saindo["sim"] = True
        icone.stop()
        janela.destroy()

    def texto(nome, rotulo):
        def gerar(item):
            e = carteiro.ler_estado().get(nome, {})
            if not e.get("conectado"):
                return f"{rotulo}: desconectado"
            bat = e.get("bateria")
            return f"{rotulo}: {bat} %" if bat is not None else f"{rotulo}: conectado"
        return gerar

    # --- atalhos rápidos (gravam em segundo plano pelo carteiro) ---
    def em_fundo(funcao):
        threading.Thread(target=funcao, daemon=True).start()

    def itens_dpi():
        m = carteiro.ler_estado().get("mouse", {})
        if not m.get("dpi"):
            return [pystray.MenuItem("Mouse desconectado", None, enabled=False)]
        def item(i):
            return pystray.MenuItem(f"{m['dpi'][i]:,}".replace(",", ".") + " DPI",
                                    lambda: em_fundo(lambda: carteiro.executar("mouse", lambda x: x.gravar_dpi(ativo=i))),
                                    checked=lambda _: carteiro.ler_estado().get("mouse", {}).get("ativo") == i, radio=True)
        return [item(i) for i in range(m.get("niveis", 6))]

    def itens_brilho():
        t = carteiro.ler_estado().get("teclado", {})
        if t.get("brilho") is None:
            return [pystray.MenuItem("Teclado desconectado", None, enabled=False)]
        def item(v):
            return pystray.MenuItem("Desligada" if v == 0 else f"Brilho {v}",
                                    lambda: em_fundo(lambda: (api._sem_efeito_app(),  # como a aba Luz: o efeito do app cobriria o brilho
                                                              carteiro.executar("teclado", lambda x: x.alterar(brilho=v), limite=60))),
                                    checked=lambda _: carteiro.ler_estado().get("teclado", {}).get("brilho") == v, radio=True)
        return [item(v) for v in range(10)]

    def alternar_inicio(icone, item):
        definir_inicio_com_windows(not inicia_com_windows())

    menu = pystray.Menu(
        pystray.MenuItem("Abrir", mostrar_janela, default=True),
        pystray.MenuItem(texto("mouse", "Mouse"), None, enabled=False),
        pystray.MenuItem(texto("teclado", "Teclado"), None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("DPI do mouse", pystray.Menu(itens_dpi)),
        pystray.MenuItem("Luz do teclado", pystray.Menu(itens_brilho)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Iniciar com o Windows", alternar_inicio, checked=lambda _: inicia_com_windows()),
        pystray.MenuItem("Criar atalho na área de trabalho", lambda: em_fundo(criar_atalho_area_de_trabalho)),
        pystray.MenuItem("Sair", sair),
    )
    icone = pystray.Icon("gerenciador_perifericos", imagem_icone(), f"{NOME} (beta {VERSAO})", menu)
    icone.run_detached()
    webview.start(icon=icone_janela)
    carteiro.parar(esperar=120)  # termina a gravação em andamento antes de morrer a thread daemon
    if not saindo["sim"]:
        icone.stop()
    registrar("encerrado")


if __name__ == "__main__":
    main()
