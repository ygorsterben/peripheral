"""Efeitos de luz feitos pelo app (cor ao vivo): o Carteiro pede um quadro por vez e manda ao teclado.

Cada efeito tem `quadro()` → 378 bytes (126 × R G B na ordem de INDICE_TECLA) e `parar()`. Só funcionam com o app
aberto; ao desligar, o Carteiro regrava o bloco de configuração e o teclado volta ao efeito gravado nele.
"""
import colorsys
import math
import threading
import time
import warnings

from perifericos.teclado import INDICE_TECLA, QUADRO_AO_VIVO

# ---------- layout (o mesmo de desenharTeclado em app/ui/app.js): nome → (x do centro, fileira) ----------
_NAV, _NUM, LARGURA, FILEIRAS = 15.25, 16.5, 20.5, 6


def _layout():
    L = {}

    def put(n, x, r, w=1.0):
        L[n] = (x + w / 2, r)
    put("esc", 0, 0)
    for i, k in enumerate(["f1", "f2", "f3", "f4"]):
        put(k, 2 + i, 0)
    for i, k in enumerate(["f5", "f6", "f7", "f8"]):
        put(k, 6.5 + i, 0)
    for i, k in enumerate(["f9", "f10", "f11", "f12"]):
        put(k, 11 + i, 0)
    put("del", _NAV, 0); put("scroll", _NUM, 0); put("calc", _NUM + 1, 0)
    for i, k in enumerate(["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="]):
        put(k, i, 1)
    put("back", 13, 1, 2); put("home", _NAV, 1)
    for i, k in enumerate(["numlock", "num/", "num*", "num-"]):
        put(k, _NUM + i, 1)
    put("tab", 0, 2, 1.5)
    for i, k in enumerate(["q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "[", "]"]):
        put(k, 1.5 + i, 2)
    put("\\", 13.5, 2, 1.5); put("pgup", _NAV, 2)
    for i, k in enumerate(["num7", "num8", "num9"]):
        put(k, _NUM + i, 2)
    put("num+", _NUM + 3, 2)
    put("caps", 0, 3, 1.75)
    for i, k in enumerate(["a", "s", "d", "f", "g", "h", "j", "k", "l", ";", "'"]):
        put(k, 1.75 + i, 3)
    put("enter", 12.75, 3, 2.25); put("pgdn", _NAV, 3)
    for i, k in enumerate(["num4", "num5", "num6"]):
        put(k, _NUM + i, 3)
    put("shift", 0, 4, 2.25)
    for i, k in enumerate(["z", "x", "c", "v", "b", "n", "m", ",", ".", "/"]):
        put(k, 2.25 + i, 4)
    put("rshift", 12.25, 4, 1.75); put("up", 14.25, 4)
    for i, k in enumerate(["num1", "num2", "num3"]):
        put(k, _NUM + i, 4)
    put("numenter", _NUM + 3, 4)
    put("ctrl", 0, 5, 1.25); put("win", 1.25, 5, 1.25); put("alt", 2.5, 5, 1.25); put("space", 3.75, 5, 6.25)
    put("ralt", 10, 5); put("fn", 11, 5, 1.25)
    put("left", 13.25, 5); put("down", 14.25, 5); put("right", _NAV, 5); put("num0", _NUM, 5, 2); put("num.", _NUM + 2, 5)
    return L


LAYOUT = _layout()
# (índice da matriz, x do centro, fileira) das teclas que existem no desenho e na matriz de luz
TECLAS = [(INDICE_TECLA[n], x, r) for n, (x, r) in LAYOUT.items() if n in INDICE_TECLA and INDICE_TECLA[n] < 126]
NOME_DO_INDICE = {INDICE_TECLA[n]: n for n in LAYOUT if n in INDICE_TECLA}


def _rgb(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, max(0.0, min(1.0, v)))
    return bytes((round(r * 255), round(g * 255), round(b * 255)))


def _quantizar(c, passo=32):
    """Arredonda as cores: no receptor cada cor diferente custa um grupo a mais no pacote."""
    return bytes(min(255, round(v / passo) * passo) for v in c)


def teclas_acesas(quadro):
    """Quadro → {nome: "RRGGBB"} só das teclas acesas (para a prévia na tela)."""
    return {NOME_DO_INDICE[i]: quadro[3 * i:3 * i + 3].hex().upper()
            for i in NOME_DO_INDICE if i < 126 and any(quadro[3 * i:3 * i + 3])}


# ---------- som do PC ----------
class Ouvido(threading.Thread):
    """Ouve o que sai pelo alto-falante/fone padrão (loopback do Windows, sem microfone) e mantém o nível de
    BANDAS faixas de frequência (0..1, com ganho automático). Se o aparelho de som muda, reabre sozinho."""
    BANDAS = 20
    TAXA, BLOCO = 48000, 1024

    def __init__(self):
        super().__init__(name="ouvido", daemon=True)
        self.niveis = [0.0] * self.BANDAS
        self.grave = 0.0
        self.erro = None
        self._parar = threading.Event()
        self._teto = 1e-3

    def parar(self):
        self._parar.set()

    def run(self):
        try:
            import numpy as np
            import soundcard as sc
        except ImportError as e:  # .exe sem a biblioteca, por exemplo: a tela mostra o motivo
            self.erro = f"sem a biblioteca de áudio ({e.name})"
            return
        warnings.filterwarnings("ignore", module="soundcard")
        n = self.BLOCO * 2
        janela = np.hanning(n)
        freqs = np.fft.rfftfreq(n, 1 / self.TAXA)
        limites = np.geomspace(40, 16000, self.BANDAS + 1)
        faixas = [np.where((freqs >= a) & (freqs < b))[0] for a, b in zip(limites[:-1], limites[1:])]
        faixas = [f if len(f) else np.array([np.argmin(abs(freqs - a))]) for f, a in zip(faixas, limites[:-1])]
        buf = np.zeros(n)
        while not self._parar.is_set():
            try:
                saida = sc.default_speaker()
                mic = sc.get_microphone(id=str(saida.name), include_loopback=True)
                with mic.recorder(samplerate=self.TAXA, blocksize=self.BLOCO) as rec:
                    self.erro = None
                    conferido = time.monotonic()
                    while not self._parar.is_set():
                        if time.monotonic() - conferido > 1:
                            conferido = time.monotonic()
                            if str(sc.default_speaker().name) != str(saida.name):
                                break  # trocou o aparelho de som padrão: reabre
                        d = rec.record(numframes=self.BLOCO)
                        mono = d.mean(axis=1) if d.ndim > 1 else d
                        buf = np.concatenate([buf[len(mono):], mono])[-n:]
                        esp = np.abs(np.fft.rfft(buf * janela))
                        bruto = np.array([esp[f].mean() for f in faixas]) * np.linspace(1, 3, self.BANDAS)
                        self._teto = max(self._teto * 0.995, float(bruto.max()), 1e-3)  # ganho automático
                        alvo = np.clip(bruto / self._teto, 0, 1) ** 0.8
                        for i, v in enumerate(alvo):  # sobe rápido, desce devagar
                            self.niveis[i] = v if v > self.niveis[i] else self.niveis[i] * 0.82 + v * 0.18
                        self.grave = max(self.niveis[:4])
            except Exception as e:  # sem aparelho de som, driver ocupado…: tenta de novo daqui a pouco
                self.erro = str(e)
                self.niveis = [0.0] * self.BANDAS
                self._parar.wait(2)


class Musica:
    """Efeito Música. modo: "barras" (espectro em colunas) ou "pulso" (o teclado inteiro pulsa com o grave).
    sensibilidade 1..5; cor "RRGGBB" ou None = colorido."""
    MODOS = ("barras", "pulso")

    def __init__(self, modo="barras", sensibilidade=3, cor=None):
        self.ajustar(modo, sensibilidade, cor)
        self._ouvido = Ouvido()
        self._ouvido.start()
        self._t0 = time.monotonic()

    @classmethod
    def validar(cls, modo="barras", sensibilidade=3, cor=None):
        """Erro (ValueError) se alguma opção for inválida — antes de mexer no efeito que está rodando."""
        if modo not in cls.MODOS:
            raise ValueError(f"modo desconhecido: {modo}")
        if not 1 <= int(sensibilidade) <= 5:
            raise ValueError("sensibilidade de 1 a 5")
        if cor and len(bytes.fromhex(cor)) != 3:
            raise ValueError(f"cor inválida: {cor}")

    def ajustar(self, modo="barras", sensibilidade=3, cor=None):
        self.validar(modo, sensibilidade, cor)
        self.modo = modo
        self.ganho = 0.55 + 0.25 * int(sensibilidade)
        self.cor = bytes.fromhex(cor) if cor else None

    @property
    def erro(self):
        return self._ouvido.erro

    def parar(self):
        self._ouvido.parar()

    def quadro(self):
        q = bytearray(QUADRO_AO_VIVO)
        niveis = [min(1.0, v * self.ganho) for v in self._ouvido.niveis]
        t = time.monotonic() - self._t0
        if self.modo == "barras":
            nb = len(niveis)
            for i, x, r in TECLAS:
                banda = min(nb - 1, int(x / LARGURA * nb))
                altura = niveis[banda] * FILEIRAS          # quantas fileiras acendem, de baixo para cima
                degrau = FILEIRAS - 1 - r                   # 0 = fileira de baixo
                if altura <= degrau:
                    continue
                v = min(1.0, altura - degrau)               # a fileira do topo da barra acende em parte
                if self.cor:
                    c = bytes(round(ch * v) for ch in self.cor)
                else:                                       # verde embaixo → amarelo → vermelho no alto
                    c = _rgb(0.33 - 0.33 * degrau / (FILEIRAS - 1), 1, v)
                q[3 * i:3 * i + 3] = _quantizar(c)
        else:  # pulso
            g = min(1.0, self._ouvido.grave * self.ganho)
            for i, x, r in TECLAS:
                if self.cor:
                    c = bytes(round(ch * g) for ch in self.cor)
                else:
                    c = _rgb(t / 12 + x / LARGURA * 0.35, 1, g)
                q[3 * i:3 * i + 3] = _quantizar(c, 48)
        return bytes(q)


# ---------- teclas apertadas (mapa de digitação) ----------
# código de varredura (layout físico, não depende do idioma do Windows) → nome da tecla em LAYOUT
_VARREDURA = {0x01: "esc", 0x29: "`", 0x0C: "-", 0x0D: "=", 0x0E: "back", 0x0F: "tab", 0x1A: "[", 0x1B: "]",
              0x2B: "\\", 0x3A: "caps", 0x27: ";", 0x28: "'", 0x1C: "enter", 0x2A: "shift", 0x33: ",", 0x34: ".",
              0x35: "/", 0x36: "rshift", 0x1D: "ctrl", 0x38: "alt", 0x39: "space", 0x46: "scroll", 0x57: "f11",
              0x58: "f12", 0x37: "num*", 0x4A: "num-", 0x4E: "num+", 0x53: "num.", 0x52: "num0", 0x4F: "num1",
              0x50: "num2", 0x51: "num3", 0x4B: "num4", 0x4C: "num5", 0x4D: "num6", 0x47: "num7", 0x48: "num8",
              0x49: "num9", 0x45: "numlock",
              **{0x02 + i: k for i, k in enumerate("1234567890")},
              **{0x10 + i: k for i, k in enumerate("qwertyuiop")},
              **{0x1E + i: k for i, k in enumerate("asdfghjkl")},
              **{0x2C + i: k for i, k in enumerate("zxcvbnm")},
              **{0x3B + i: f"f{i + 1}" for i in range(10)}}
# com a marca "estendida": as teclas de navegação dividem o código com as do numérico
_VARREDURA_EXT = {0x1C: "numenter", 0x35: "num/", 0x38: "ralt", 0x1D: "ctrl", 0x5B: "win", 0x45: "numlock",
                  0x47: "home", 0x49: "pgup", 0x51: "pgdn", 0x53: "del", 0x48: "up", 0x4B: "left", 0x4D: "right",
                  0x50: "down"}
_VK_CALC = 0xB7


def nome_da_tecla(varredura, estendida, vk=0):
    if vk == _VK_CALC:
        return "calc"
    if vk == 0x13:  # Pause usa a mesma varredura (0x45) do Num Lock
        return None
    return (_VARREDURA_EXT if estendida else _VARREDURA).get(varredura)


class Contagem:
    """Conta as teclas apertadas no PC enquanto algum mapa de digitação está em uso (ligado ou na prévia).
    Guarda só {tecla: vezes}: hoje (zera ao virar o dia), sempre e ao vivo (esfria sozinho, não é salvo)."""
    MEIA_VIDA = 30  # s: no modo ao vivo, uma tecla parada perde metade do calor a cada 30 s
    SALVAR_A_CADA = 30

    def __init__(self):
        self._trava = threading.Lock()
        self._trava_arquivo = threading.Lock()  # uma gravação por vez, na ordem das fotos
        self._usuarios = 0
        self._gancho = None
        self._carregado = False
        self.sempre, self.hoje, self.dia = {}, {}, ""
        self.vivo, self._t_vivo = {}, time.monotonic()
        self._sujo, self._salvo = False, time.monotonic()
        self.erro = None

    def _carregar(self):
        from .dados import contagem_teclas
        d = contagem_teclas()
        if d is None:  # arquivo existe mas não abriu agora: não sobrescrever (tenta de novo no próximo usar)
            self.erro = "não leu a contagem salva; tenta de novo ao religar"
            return
        conta =lambda x: {k: int(v) for k, v in x.items() if isinstance(v, int) and v > 0} if isinstance(x, dict) else {}
        self.sempre, self.hoje, self.dia = conta(d.get("sempre")), conta(d.get("hoje")), str(d.get("dia", ""))
        self._carregado = True

    def _virar_dia(self):
        hoje = time.strftime("%Y-%m-%d")
        if self.dia != hoje:
            self.dia, self.hoje = hoje, {}
            self._sujo = True

    def usar(self):
        with self._trava:
            if not self._carregado:
                self._carregar()
            self._usuarios += 1
            if self._gancho is None or not self._gancho.is_alive():  # o que falhou ao instalar tenta de novo
                self._gancho = _Gancho(self)
                self._gancho.start()

    def soltar(self):
        with self._trava:
            self._usuarios = max(0, self._usuarios - 1)
            gancho = self._gancho if self._usuarios == 0 else None
            if gancho:
                self._gancho = None
        if gancho:
            gancho.parar()
            self.salvar()

    def apertou(self, nome):
        with self._trava:
            self._esfriar()
            self._virar_dia()
            for d in (self.sempre, self.hoje):
                d[nome] = d.get(nome, 0) + 1
            self.vivo[nome] = self.vivo.get(nome, 0.0) + 1.0
            self._sujo = True

    def _esfriar(self):
        agora = time.monotonic()
        f = 0.5 ** ((agora - self._t_vivo) / self.MEIA_VIDA)
        self._t_vivo = agora
        self.vivo = {k: v * f for k, v in self.vivo.items() if v * f > 0.05}

    def ler(self, modo):
        with self._trava:
            if modo == "aovivo":
                self._esfriar()
                return dict(self.vivo)
            self._virar_dia()
            return dict(self.hoje if modo == "hoje" else self.sempre)

    def zerar(self, modo):
        with self._trava:
            if not self._carregado:
                self._carregar()
            if modo == "sempre":
                self.sempre = {}
            elif modo == "hoje":
                self.hoje = {}
            else:
                self.vivo = {}
            self._sujo = True
        self.salvar()

    def salvar(self, se_passou=False):
        from .dados import guardar_contagem
        with self._trava_arquivo:
            with self._trava:
                if not self._carregado or not self._sujo or (
                        se_passou and time.monotonic() - self._salvo < self.SALVAR_A_CADA):
                    return
                dados = {"sempre": dict(self.sempre), "dia": self.dia, "hoje": dict(self.hoje)}
                self._sujo, self._salvo = False, time.monotonic()
            try:
                guardar_contagem(dados)
            except OSError:
                with self._trava:
                    self._sujo = True  # tenta de novo na próxima


class _Gancho(threading.Thread):
    """Gancho de teclado do Windows (WH_KEYBOARD_LL): avisa a Contagem de cada tecla apertada. Segurar a tecla
    (repetição automática) conta uma vez; teclas mandadas por programas (injetadas) não contam."""

    def __init__(self, contagem):
        super().__init__(name="gancho-teclado", daemon=True)
        self._contagem = contagem
        self._tid = None
        self._pronto = threading.Event()

    def parar(self):
        self._pronto.wait(10)
        if self._tid:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)  # WM_QUIT

    def run(self):
        import ctypes
        from ctypes import wintypes
        try:
            user32, kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32")

            class KBD(ctypes.Structure):
                _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                            ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]
            PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
            user32.SetWindowsHookExW.argtypes = [ctypes.c_int, PROC, wintypes.HINSTANCE, wintypes.DWORD]
            user32.SetWindowsHookExW.restype = wintypes.HHOOK
            user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
            user32.CallNextHookEx.restype = ctypes.c_ssize_t
            kernel32.GetModuleHandleW.restype = wintypes.HMODULE
            presas = set()

            def proc(n, w, l):
                try:
                    if n == 0:
                        k = ctypes.cast(l, ctypes.POINTER(KBD)).contents
                        nome = nome_da_tecla(k.scanCode, k.flags & 0x01, k.vkCode)
                        if nome and not k.flags & 0x10:          # 0x10 = injetada por programa
                            if w in (0x0100, 0x0104):            # WM_KEYDOWN, WM_SYSKEYDOWN
                                if nome not in presas:
                                    presas.add(nome)
                                    self._contagem.apertou(nome)
                            else:
                                presas.discard(nome)
                except Exception:
                    pass  # nunca travar o teclado do Windows por erro aqui
                return user32.CallNextHookEx(None, n, w, l)

            self._proc = PROC(proc)  # guardar a referência: o Windows chama de volta enquanto o gancho existir
            gancho = user32.SetWindowsHookExW(13, self._proc, kernel32.GetModuleHandleW(None), 0)  # WH_KEYBOARD_LL
            if not gancho:
                raise OSError(f"o Windows recusou o gancho de teclado (erro {ctypes.get_last_error()})")
            msg = wintypes.MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # cria a fila: o WM_QUIT de parar() não se perde
            self._tid = kernel32.GetCurrentThreadId()
            self._contagem.erro = None
            self._pronto.set()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
            user32.UnhookWindowsHookEx(gancho)
        except Exception as e:
            self._contagem.erro = str(e)
        finally:
            self._pronto.set()


CONTAGEM = Contagem()


def pintar_mapa(contas, modo):
    """{tecla: vezes} → quadro: frio (azul, pouco usada) → quente (vermelho, mais usada); nunca usada = apagada."""
    q = bytearray(QUADRO_AO_VIVO)
    if not contas:
        return bytes(q)
    maior = max(contas.values())
    for i, _x, _r in TECLAS:
        n = contas.get(NOME_DO_INDICE[i], 0)
        if n <= 0:
            continue
        if modo == "aovivo":   # 1 toque fica frio; ~8 toques recentes = quente
            v = min(1.0, n / max(maior, 8.0))
        else:                  # escala log: a barra de espaço não deixa todas as outras azuis
            v = math.log1p(n) / math.log1p(maior) if maior > 1 else 1.0
        v = round(v * 7) / 7   # 8 degraus: no receptor cada cor diferente custa um grupo a mais
        q[3 * i:3 * i + 3] = _rgb(0.66 * (1 - v), 1, 1)
    return bytes(q)


class MapaDigitacao:
    """Efeito Mapa de digitação. modo: "aovivo", "hoje" ou "sempre". Sensibilidade e cor vêm do painel e não
    se aplicam (as cores são sempre frio → quente)."""
    MODOS = ("aovivo", "hoje", "sempre")

    def __init__(self, modo="aovivo", sensibilidade=3, cor=None):
        self.ajustar(modo, sensibilidade, cor)
        self._parado = False
        CONTAGEM.usar()

    @classmethod
    def validar(cls, modo="aovivo", sensibilidade=3, cor=None):
        if modo not in cls.MODOS:
            raise ValueError(f"modo desconhecido: {modo}")

    def ajustar(self, modo="aovivo", sensibilidade=3, cor=None):
        self.validar(modo)
        self.modo = modo

    @property
    def erro(self):
        return CONTAGEM.erro

    def parar(self):
        if not self._parado:
            self._parado = True
            CONTAGEM.soltar()

    def quadro(self):
        CONTAGEM.salvar(se_passou=True)
        return pintar_mapa(CONTAGEM.ler(self.modo), self.modo)


# ---------- aviso ----------
BATERIAS = dict  # o Carteiro troca por uma função que devolve {aparelho: %} dos conectados
BATERIA_BAIXA = 20
TECLA_MICROFONE = "scroll"
FILEIRA_F = [f"f{i}" for i in range(1, 13)]
CLARAO = 1.2  # s que o clarão da notificação leva para sumir


class Vigia(threading.Thread):
    """Confere os sinais do Windows (app/sinais.py) enquanto o Aviso está em uso: travas 4×/s, microfone e
    notificação 1×/s."""

    def __init__(self):
        super().__init__(name="vigia", daemon=True)
        self.caps = self.num = self.mic = False
        self.notificou = None  # time.monotonic() da última notificação nova
        self._parar = threading.Event()

    def parar(self):
        self._parar.set()

    def run(self):
        from . import sinais
        try:
            sinais.iniciar_com()
        except OSError:
            pass
        ultima, n = sinais.ultima_notificacao(), 0
        while not self._parar.wait(0.25):
            try:
                self.caps, self.num = sinais.travas()
                n += 1
                if n % 4:
                    continue
                self.mic = bool(sinais.microfone_em_uso())  # leitura falhou = apaga (não fica preso aceso)
                nova = sinais.ultima_notificacao()
                if nova is not None:
                    if ultima is not None and nova > ultima:
                        self.notificou = time.monotonic()
                    ultima = nova
            except Exception:  # um sinal com erro não pode congelar os outros
                pass


def pintar_aviso(cor, forte, caps=False, num=False, mic=False, bateria_baixa=False, clarao=0.0, t=0.0):
    """Fundo na cor escolhida (fraco = 25 %) e os avisos por cima. clarao 0..1 clareia o teclado todo."""
    q = bytearray(QUADRO_AO_VIVO)
    fundo = bytes(round(c * (1.0 if forte else 0.25)) for c in cor)
    luz = b"\xff\xd4\x00" if cor == b"\xff\xff\xff" else b"\xff\xff\xff"  # trava acesa se destaca do fundo
    acesas = {}
    if bateria_baixa:  # pulsa 1×/s
        acesas.update(dict.fromkeys(FILEIRA_F, bytes((round(255 * (0.6 + 0.4 * math.sin(t * 2 * math.pi))), 0, 0))))
    if caps:
        acesas["caps"] = luz
    if num:
        acesas["numlock"] = luz
    if mic:
        acesas[TECLA_MICROFONE] = b"\xff\x00\x00"
    for i, _x, _r in TECLAS:
        c = acesas.get(NOME_DO_INDICE[i], fundo)
        if clarao > 0:
            c = bytes(round(a + (255 - a) * clarao) for a in c)
        q[3 * i:3 * i + 3] = _quantizar(c)
    return bytes(q)


class Aviso:
    """Efeito Aviso: cor de fundo e avisos por cima (travas, microfone, bateria baixa, notificação).
    modo: "fraco" ou "forte" (força do fundo); cor "RRGGBB" (None = roxo); sensibilidade não se aplica."""
    MODOS = ("fraco", "forte")
    COR_PADRAO = "9B4DFF"

    def __init__(self, modo="fraco", sensibilidade=3, cor=None):
        self.ajustar(modo, sensibilidade, cor)
        self._vigia = Vigia()
        self._vigia.start()

    @classmethod
    def validar(cls, modo="fraco", sensibilidade=3, cor=None):
        if modo not in cls.MODOS:
            raise ValueError(f"modo desconhecido: {modo}")
        if cor and len(bytes.fromhex(cor)) != 3:
            raise ValueError(f"cor inválida: {cor}")

    def ajustar(self, modo="fraco", sensibilidade=3, cor=None):
        self.validar(modo, sensibilidade, cor)
        self.forte = modo == "forte"
        self.cor = bytes.fromhex(cor or self.COR_PADRAO)

    erro = None

    def parar(self):
        self._vigia.parar()

    def quadro(self):
        v, agora = self._vigia, time.monotonic()
        baixa = any(isinstance(p, (int, float)) and 0 < p < BATERIA_BAIXA for p in BATERIAS().values())
        clarao = max(0.0, 1 - (agora - v.notificou) / CLARAO) if v.notificou else 0.0
        return pintar_aviso(self.cor, self.forte, v.caps, v.num, v.mic, baixa, clarao, agora)


EFEITOS = {"musica": Musica, "mapa": MapaDigitacao, "aviso": Aviso}
