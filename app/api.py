"""Api: o que a interface (app/ui) chama por window.pywebview.api. Toda conversa com os aparelhos passa pelo Carteiro."""
import json
import threading
import time

from perifericos.mouse import (BOTAO_TRAVADO, BOTOES_PADRAO, FUNCOES_ATALHO, FUNCOES_MIDIA, arredondar_dpi, botao_macro,
                               montar_funcao, montar_macro)
from perifericos.teclado import (ENTRADA_SEM_FUNCAO, entrada_macro, entrada_midia, entrada_tecla, montar_macros,
                                 montar_tabela_teclas, mudar_cor)

from . import NOME, VERSAO
from .dados import (PASTA_DADOS, cores_por_tecla, cores_teclado, gravar_atomico, guardar_cores_por_tecla,
                    guardar_cores_teclado, guardar_macro_mouse, guardar_macros, guardar_teclas_trocadas,
                    macros_guardadas, macros_mouse_estrito)
from .efeitos import EFEITOS as EFEITOS_APP, teclas_acesas
from .sistema import registrar

ARQUIVO_PREFERENCIAS = PASTA_DADOS / "preferencias.json"
_trava_prefs = threading.Lock()  # de módulo: há várias instâncias de Api


def copia_no_pc(guardar, *args):
    """A cópia no PC depois de gravar no aparelho: se falhar, só avisa no registro (o aparelho já mudou, então a
    operação não falhou; a tela mostra o estado lido de volta)."""
    try:
        guardar(*args)
    except (OSError, ValueError) as e:
        registrar(f"AVISO cópia no PC não gravada ({guardar.__name__}): {e}")


# Sombra (9), Varredura (14) e Redemoinho (18): o software oficial do F99 Pro esconde e o teclado apaga se gravados.
EFEITOS_SEM_FIRMWARE = {9, 14, 18}


class Api:
    """Funções que a interface (JavaScript) chama: window.pywebview.api.<nome>()."""

    def __init__(self, carteiro):
        self._carteiro = carteiro
        self._previa = None  # efeito do app rodando só para a prévia na tela
        self._trava_previa = threading.Lock()  # o pywebview chama a api em threads simultâneas

    def estado(self):
        return self._carteiro.ler_estado()

    def atualizar(self):
        self._carteiro.atualizar()
        return True

    def versao(self):
        return {"nome": NOME, "versao": VERSAO}

    def registrar(self, texto):
        """Erros e avisos da interface vão para o arquivo de registro do app (ver sistema.registrar)."""
        registrar(f"[interface] {texto}")
        return True

    # -- preferências da interface (%APPDATA%, porque a janela não guarda nada entre aberturas)

    def preferencias(self):
        try:
            return json.loads(ARQUIVO_PREFERENCIAS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def salvar_preferencia(self, chave, valor):
        with _trava_prefs:
            prefs = self.preferencias()
            prefs[str(chave)] = valor
            gravar_atomico(ARQUIVO_PREFERENCIAS, json.dumps(prefs, ensure_ascii=False, indent=1))
        return True

    # -- mouse (cada função grava, relê e devolve {"ok": bool, "erro": str})

    def mouse_dpi_ativo(self, indice):
        return self._carteiro.executar("mouse", lambda m: m.gravar_dpi(ativo=int(indice)))

    def mouse_tabela(self, dpis, niveis, ativo, cores):
        def gravar(m):
            # ativo None = o usuário não mexeu: mantém o nível que o mouse tem agora
            m.gravar_dpi([arredondar_dpi(int(d)) for d in dpis], None if ativo is None else int(ativo), int(niveis))
            novas = [bytes.fromhex(c) for c in cores]
            if novas != m.cores():
                m.gravar_cores(novas)
        return self._carteiro.executar("mouse", gravar)

    def mouse_polling(self, hz):
        return self._carteiro.executar("mouse", lambda m: m.gravar_polling(int(hz)))

    def mouse_sono(self, minutos):
        return self._carteiro.executar("mouse", lambda m: m.gravar_sono(int(minutos)))

    # -- efeitos do app (cor ao vivo; só com o app aberto)

    def efeito_app_ligar(self, nome, opcoes):
        r = self._carteiro.ligar_efeito(str(nome), opcoes or {})
        if r.get("ok"):
            self.salvar_preferencia("efeito_app", {"nome": str(nome), "opcoes": opcoes or {}})  # volta ao reabrir
        return r

    def efeito_app_desligar(self):
        self.salvar_preferencia("efeito_app", None)
        return self._carteiro.desligar_efeito()

    def efeito_app_previa(self, nome, opcoes):
        """Teclas acesas do quadro atual {nome: "RRGGBB"}, para a prévia na tela. Com o efeito ligado vem o que está
        indo para o teclado; desligado, um efeito só para a prévia (para depois de 5 s sem pedidos)."""
        if self._carteiro.ultimo_quadro is not None:
            return teclas_acesas(self._carteiro.ultimo_quadro)
        classe = EFEITOS_APP.get(str(nome))
        try:
            if classe is None:
                raise ValueError(nome)
            classe.validar(**(opcoes or {}))
        except (ValueError, TypeError):
            return {}
        with self._trava_previa:
            p = self._previa
            if p is None or p["nome"] != nome:
                if p:
                    p["efeito"].parar()
                p = self._previa = {"nome": nome, "efeito": classe(**(opcoes or {})), "quando": time.monotonic()}
                threading.Thread(target=self._vigiar_previa, args=(p,), daemon=True).start()
            else:
                p["efeito"].ajustar(**(opcoes or {}))
            p["quando"] = time.monotonic()
            return teclas_acesas(p["efeito"].quadro())

    def _vigiar_previa(self, p):
        """Um vigia por prévia: para só a `p`, e só se ela continuar parada (se foi renovada, segue vigiando)."""
        while True:
            while time.monotonic() - p["quando"] < 5:
                time.sleep(1)
            with self._trava_previa:
                if time.monotonic() - p["quando"] < 5:
                    continue
                if self._previa is p:
                    self._previa = None
                p["efeito"].parar()
                return

    def _sem_efeito_app(self):
        """Antes de gravar um efeito no teclado: desliga o efeito do app (senão os quadros cobrem o efeito novo)."""
        if self._carteiro.ler_estado()["teclado"].get("efeito_app"):
            self.salvar_preferencia("efeito_app", None)
            self._carteiro.desligar_efeito()

    # -- teclado

    def teclado_luz(self, efeito, brilho, velocidade, colorido, cor):
        """Aplica efeito + brilho/velocidade/colorido + cor de uma vez (como o software: bloco e depois cores)."""
        efeito = int(efeito)
        if not 1 <= efeito <= 18:
            return {"ok": False, "erro": "efeito ainda não suportado pelo app"}
        if efeito in EFEITOS_SEM_FIRMWARE:
            return {"ok": False, "erro": "este teclado não tem esse efeito (a luz apagaria)"}
        if not (0 <= int(brilho) <= 4 and 0 <= int(velocidade) <= 4):
            return {"ok": False, "erro": "brilho e velocidade vão de 0 a 4"}
        self._sem_efeito_app()

        def gravar(t):
            cores = cores_teclado()
            if cor:
                cores = mudar_cor(cores, efeito, bytes.fromhex(cor))
            t.alterar(efeito=efeito, brilho=int(brilho), velocidade=int(velocidade), colorido=bool(colorido),
                      cores=cores)
            copia_no_pc(guardar_cores_teclado, cores)
        return self._carteiro.executar("teclado", gravar, limite=60)

    def teclado_por_tecla(self, cores=None):
        """Liga a luz por tecla com {tecla: "RRGGBB"} (sem cores = a cópia guardada) e guarda a cópia."""
        cores = {str(k): str(v).upper() for k, v in (cores if cores is not None else cores_por_tecla()).items() if len(str(v)) == 6}
        self._sem_efeito_app()

        def gravar(t):
            t.aplicar_por_tecla(cores)
            copia_no_pc(guardar_cores_por_tecla, cores)
        return self._carteiro.executar("teclado", gravar, limite=90)

    def teclado_teclas(self, trocas, macros=None):
        """Grava a tabela de teclas: {tecla: {"tipo": "tecla"|"midia"|"atalho"|"macro"|"desativar", "valor": ...}}.
        Teclas fora de `trocas` ficam no padrão. `macros` = [{"nome", "eventos": [[solta, ms, tecla], ...]}] (sem
        ele, vale a cópia guardada); tipo "macro" tem valor = posição na lista."""
        try:
            macros = macros_guardadas() if macros is None else [
                {"nome": str(m["nome"]), "eventos": [[bool(e[0]), int(e[1]), int(e[2])] for e in m["eventos"]]}
                for m in macros]
            bloco_macros = montar_macros([(m["nome"], m["eventos"]) for m in macros]) if macros else None
            entradas = {}
            for nome, f in (trocas or {}).items():
                if f["tipo"] == "macro":
                    if not 0 <= int(f["valor"]) < len(macros):
                        raise ValueError(f"a tecla {nome} aponta para uma macro que não existe")
                    entradas[nome] = entrada_macro(int(f["valor"]), int(f.get("vezes", 1)), str(f.get("modo", "vezes")))
                elif f["tipo"] == "tecla":
                    entradas[nome] = entrada_tecla(int(f["valor"]), int(f.get("modificadores", 0)))
                elif f["tipo"] in ("midia", "atalho"):
                    tabela = FUNCOES_MIDIA if f["tipo"] == "midia" else FUNCOES_ATALHO
                    entradas[nome] = entrada_midia(tabela[f["valor"]])
                elif f["tipo"] == "desativar":
                    entradas[nome] = ENTRADA_SEM_FUNCAO
                else:
                    raise ValueError(f"tipo desconhecido: {f['tipo']}")
            tabela_bytes = montar_tabela_teclas(entradas)
        except (KeyError, ValueError, TypeError) as e:
            return {"ok": False, "erro": f"troca inválida: {e}"}

        usa_macro = bool(bloco_macros) and any(f["tipo"] == "macro" for f in (trocas or {}).values())

        def gravar(t):
            if usa_macro:
                t.gravar_macros(bloco_macros)  # macros antes da tabela: se falhar, nenhuma tecla aponta para macro ausente
            t.gravar_teclas(tabela_bytes)
            copia_no_pc(guardar_teclas_trocadas, trocas or {})
            copia_no_pc(guardar_macros, macros)
        return self._carteiro.executar("teclado", gravar, limite=90)

    def teclado_sono(self, minutos):
        return self._carteiro.executar("teclado", lambda t: t.alterar(sono_min=float(minutos)), limite=60)

    def teclado_debounce(self, estagio):
        return self._carteiro.executar("teclado", lambda t: t.alterar(debounce=int(estagio)), limite=60)

    def mouse_botao(self, indice, funcao):
        """funcao = {"tipo": "clique"|"tecla"|"midia"|"atalho"|"dpi"|"desativar"|"disparo"|"padrao", "valor": ...}
        (disparo: valor = intervalo, mais "vezes")"""
        try:
            indice = int(indice)
            if funcao.get("tipo") == "padrao":
                dados = BOTOES_PADRAO[indice]
            else:
                dados = montar_funcao(funcao["tipo"], funcao.get("valor"), funcao.get("modificadores", 0),
                                      funcao.get("vezes", 0))
        except (KeyError, ValueError, IndexError, TypeError) as e:
            return {"ok": False, "erro": f"função inválida: {e}"}
        return self._carteiro.executar("mouse", lambda m: m.gravar_botao(indice, dados))

    def mouse_macro(self, indice, eventos, modo="vezes", vezes=1):
        """Macro gravada no botão `indice`: eventos = [[solta, ms, tecla_hid], ...]; modo "vezes"|"segurar"|"ate_apertar"."""
        try:
            indice = int(indice)
            eventos = [[bool(e[0]), int(e[1]), int(e[2])] for e in eventos]
            if indice == BOTAO_TRAVADO or not 0 <= indice < len(BOTOES_PADRAO):
                raise ValueError(f"botão {indice}")
            botao_macro(indice, str(modo), int(vezes))  # valida antes de ir para a fila
            montar_macro(indice, eventos)
        except (KeyError, ValueError, IndexError, TypeError) as e:
            return {"ok": False, "erro": f"macro inválida: {e}"}
        try:
            macros_mouse_estrito()  # antes de mexer no mouse: se a cópia do PC está ilegível, recusa
        except ValueError as e:
            return {"ok": False, "erro": str(e)}

        def gravar(m):
            m.gravar_macro(indice, eventos, str(modo), int(vezes))
            copia_no_pc(guardar_macro_mouse, indice, eventos)
        return self._carteiro.executar("mouse", gravar)
