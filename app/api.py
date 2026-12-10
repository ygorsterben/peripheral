"""Api: o que a interface (app/ui) chama por window.pywebview.api. Toda conversa com os aparelhos passa pelo Carteiro."""
import json
import threading
import time

from perifericos.mouse import (BOTAO_TRAVADO, BOTOES_PADRAO, FUNCOES_ATALHO, FUNCOES_MIDIA, arredondar_dpi, botao_macro,
                               montar_funcao, montar_macro)
from perifericos.teclado import (BARRA, ENTRADA_FN2, ENTRADA_SEM_FUNCAO, IDX_TOQUE, entrada_macro, entrada_midia, entrada_tecla,
                                 montar_macros, montar_tabela_teclas, mudar_cor)

from . import NOME, VERSAO
from .dados import (ARQUIVO_CAMADAS, ARQUIVO_TECLAS, PASTA_DADOS, camadas_trocadas, cores_por_tecla, cores_teclado, gravar_atomico, guardar_camadas,
                    guardar_cores_por_tecla, guardar_cores_teclado, guardar_macro_mouse, guardar_macros,
                    guardar_teclas_trocadas, macros_guardadas, macros_mouse_estrito, teclas_trocadas)
from .efeitos import CONTAGEM, EFEITOS as EFEITOS_APP, MapaDigitacao, teclas_acesas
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

    def mapa_zerar(self, modo):
        """Zera a contagem do mapa de digitação ("hoje", "sempre" ou "aovivo")."""
        if modo not in MapaDigitacao.MODOS:
            return {"ok": False, "erro": f"modo desconhecido: {modo}"}
        CONTAGEM.zerar(modo)
        return {"ok": True}

    def efeito_app_previa(self, nome, opcoes):
        """Teclas acesas do quadro atual {nome: "RRGGBB"}, para a prévia na tela. Com o efeito ligado vem o que está
        indo para o teclado; desligado, um efeito só para a prévia (para depois de 5 s sem pedidos)."""
        quadro = self._carteiro.ultimo_quadro
        if quadro is not None:
            ligado = self._carteiro.ler_estado()["teclado"].get("efeito_app")
            if ligado and ligado.get("nome") == str(nome):  # o ligado é outro: prévia própria
                return teclas_acesas(quadro)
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
        if not (0 <= int(brilho) <= 9 and 0 <= int(velocidade) <= 4):
            return {"ok": False, "erro": "brilho vai de 0 a 9 e velocidade de 0 a 4"}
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

    @staticmethod
    def _entrada_tecla(nome, f, camada, n_macros):
        """4 bytes da tabela para uma troca {"tipo", "valor", ...}. `n_macros` None = não conferir o número da macro."""
        tipo = f["tipo"]
        if tipo == "fn2":
            if camada != "normal":
                raise ValueError("só a camada normal tem a tecla que liga a FN2")
            return ENTRADA_FN2
        if tipo == "macro":
            if n_macros is not None and not 0 <= int(f["valor"]) < n_macros:
                raise ValueError(f"a tecla {nome} aponta para uma macro que não existe")
            return entrada_macro(int(f["valor"]), int(f.get("vezes", 1)), str(f.get("modo", "vezes")))
        if tipo == "tecla":
            return entrada_tecla(int(f["valor"]), int(f.get("modificadores", 0)))
        if tipo in ("midia", "atalho"):
            return entrada_midia((FUNCOES_MIDIA if tipo == "midia" else FUNCOES_ATALHO)[f["valor"]])
        if tipo == "desativar":
            return ENTRADA_SEM_FUNCAO
        raise ValueError(f"tipo desconhecido: {tipo}")

    @classmethod
    def _tabelas(cls, normal, camadas, n_macros):
        """{camada: 512 bytes} das 4 camadas. A tecla que liga a FN2 vai também nas camadas Fn e FN2 (como o software:
        segurando ela, continua sendo FN2)."""
        fn2 = [n for n, f in normal.items() if f["tipo"] == "fn2"]
        tabelas = {"normal": montar_tabela_teclas({n: cls._entrada_tecla(n, f, "normal", n_macros) for n, f in normal.items()})}
        for c in ("fn", "fn2", "toque"):
            entradas = {n: cls._entrada_tecla(n, f, c, n_macros) for n, f in camadas.get(c, {}).items()}
            if c != "toque":
                entradas.update({n: ENTRADA_FN2 for n in fn2})
            tabelas[c] = montar_tabela_teclas(entradas, c)
        return tabelas

    def teclado_teclas(self, trocas, macros=None, camadas=None, tempo_toque=None):
        """Grava as trocas de teclas: {tecla: {"tipo": "tecla"|"midia"|"atalho"|"macro"|"desativar"|"fn2", "valor": ...}}.
        Teclas fora das trocas ficam no padrão. `macros` = [{"nome", "eventos": [[solta, ms, tecla], ...]}] (sem ele,
        vale a cópia guardada); tipo "macro" tem valor = posição na lista. `camadas` = {"fn", "fn2", "toque": trocas}
        (sem ele, só a camada normal, como antes); `tempo_toque` 1..127 = tempo da Tap, ligada só se há trocas no toque.
        Das outras camadas, só grava as páginas que mudaram em relação à cópia no PC (cada página leva 37 pacotes sem fio)."""
        trocas = trocas or {}
        try:
            macros = macros_guardadas() if macros is None else [
                {"nome": str(m["nome"]), "eventos": [[bool(e[0]), int(e[1]), int(e[2])] for e in m["eventos"]]}
                for m in macros]
            bloco_macros = montar_macros([(m["nome"], m["eventos"]) for m in macros]) if macros else None
            if camadas is None:
                tabelas = {"normal": montar_tabela_teclas(
                    {n: self._entrada_tecla(n, f, "normal", len(macros)) for n, f in trocas.items()})}
                paginas, novas, alvo_toque = ["normal"], None, None
            else:
                novas = {c: dict(camadas.get(c) or {}) for c in ("fn", "fn2", "toque")}
                tabelas = self._tabelas(trocas, novas, len(macros))
                copia = camadas_trocadas()
                try:  # o que o teclado tem, pela cópia no PC; cópia ausente ou estragada = gravar tudo
                    for arq in (ARQUIVO_TECLAS, ARQUIVO_CAMADAS):
                        json.loads(arq.read_text(encoding="utf-8"))
                    if copia.get("incerto"):
                        raise ValueError("gravação anterior incompleta")
                    antigas = self._tabelas(teclas_trocadas(), copia, None)
                except (OSError, KeyError, ValueError, TypeError):
                    antigas = {}
                paginas = ["normal"] + [c for c in ("fn", "fn2", "toque") if tabelas[c] != antigas.get(c)]
                # Tap: liga com trocas no toque; desliga só se foi o app que ligou (não mexe numa Tap do software oficial)
                alvo_toque = 0 if copia["toque"] or copia.get("tempo_toque") else None
                if novas["toque"]:
                    alvo_toque = int(tempo_toque if tempo_toque is not None else 40)
                    if not 1 <= alvo_toque <= 127:
                        raise ValueError("o tempo do toque vai de 1 a 127")
        except (KeyError, ValueError, TypeError) as e:
            return {"ok": False, "erro": f"troca inválida: {e}"}

        todas = [trocas] + (list(novas.values()) if novas else [])
        usa_macro = bool(bloco_macros) and any(f["tipo"] == "macro" for c in todas for f in c.values())

        def gravar(t):
            if usa_macro:
                t.gravar_macros(bloco_macros)  # macros antes da tabela: se falhar, nenhuma tecla aponta para macro ausente
            if novas is not None:  # marca a cópia (sem perder as trocas): se algo falhar no meio, o próximo gravar manda tudo
                # direto (sem copia_no_pc): se nem a marca grava, não mexe no teclado; leva o tempo da Tap que vai ligar
                guardar_camadas({**copia, "incerto": True, **({"tempo_toque": alvo_toque} if alvo_toque else {})})
            for c in paginas:  # ordem do software: página 0, 1, 2 (3)
                t.gravar_teclas(tabelas[c], c)
            if alvo_toque is not None:
                if t.ler_bloco()[IDX_TOQUE] != alvo_toque:
                    t.alterar(toque=alvo_toque)
            if novas is not None:
                copia_no_pc(guardar_camadas, {**novas, **({"tempo_toque": alvo_toque} if alvo_toque else {})})
            copia_no_pc(guardar_teclas_trocadas, trocas)
            copia_no_pc(guardar_macros, macros)
        return self._carteiro.executar("teclado", gravar, limite=150 if len(paginas) > 1 else 90)

    def teclado_sono(self, minutos):
        return self._carteiro.executar("teclado", lambda t: t.alterar(sono_min=float(minutos)), limite=60)

    def teclado_debounce(self, estagio):
        return self._carteiro.executar("teclado", lambda t: t.alterar(debounce=int(estagio)), limite=60)

    def teclado_modo(self, mac):
        """Modo do teclado: Mac (= Fn+Q) ou Windows (= Fn+W). Trocas de tecla e macros só valem no Windows."""
        return self._carteiro.executar("teclado", lambda t: t.alterar(modo_mac=bool(mac)), limite=60)

    def teclado_roda(self, brilho):
        """O que girar a roda faz: brilho da luz (True) ou volume do PC (False)."""
        return self._carteiro.executar("teclado", lambda t: t.alterar(roda_brilho=bool(brilho)), limite=60)

    def teclado_barra(self, nome, valor):
        """Barra de LED: nome = modo, cor, brilho ou velocidade."""
        if nome not in BARRA or not isinstance(valor, int) or not 0 <= valor <= BARRA[nome][1]:
            return {"ok": False, "erro": "valor da barra fora da faixa"}
        return self._carteiro.executar("teclado", lambda t: t.alterar(barra={nome: valor}), limite=60)

    def teclado_trava_win(self, travada):
        """Trava a tecla Win (= Fn+Win). Só vale no modo Windows."""
        return self._carteiro.executar("teclado", lambda t: t.alterar(trava_win=bool(travada)), limite=60)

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
