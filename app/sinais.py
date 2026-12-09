"""Sinais do Windows para o efeito Aviso: travas (Caps/Num Lock), microfone em uso e notificação nova.
Só leitura; cada função é barata (~10 ms) e falha devolvendo None em vez de derrubar quem chama."""
import ctypes
import os
import sqlite3
from ctypes import HRESULT, POINTER, byref, c_int, c_uint, c_void_p
from pathlib import Path


def travas():
    """(caps, num) ligadas? Vale de qualquer thread (testado com uma thread sem janela)."""
    u = ctypes.windll.user32
    return bool(u.GetKeyState(0x14) & 1), bool(u.GetKeyState(0x90) & 1)


# ---------- microfone: alguma sessão de captura ativa (Core Audio, IAudioSessionManager2) ----------
# O registro (ConsentStore\microphone, LastUsedTimeStop) não marca mais o uso neste Windows (build 26300).
class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, s):
        s = s.replace("-", "")
        super().__init__(int(s[:8], 16), int(s[8:12], 16), int(s[12:16], 16), (ctypes.c_ubyte * 8)(*bytes.fromhex(s[16:])))


_CLSID_ENUMERADOR = _GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")   # MMDeviceEnumerator
_IID_ENUMERADOR = _GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")     # IMMDeviceEnumerator
_IID_SESSOES = _GUID("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")        # IAudioSessionManager2
_CLSCTX_ALL, _CAPTURA, _ATIVOS, _SESSAO_ATIVA = 23, 1, 1, 1


def _metodo(obj, indice, *tipos):
    tabela = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    f = ctypes.WINFUNCTYPE(HRESULT, c_void_p, *tipos)(tabela[indice])
    return lambda *a: f(obj, *a)


def _soltar(obj):
    if obj.value:
        ctypes.WINFUNCTYPE(c_uint, c_void_p)(ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents[2])(obj)


def iniciar_com():
    """Chamar uma vez na thread que vai usar microfone_em_uso()."""
    ctypes.OleDLL("ole32").CoInitializeEx(None, 0)


def microfone_em_uso():
    """Algum programa capturando de algum microfone agora? (inclui entradas virtuais, como o VB-Cable)"""
    soltos = []
    try:
        enum, col, n = c_void_p(), c_void_p(), c_uint()
        ctypes.OleDLL("ole32").CoCreateInstance(byref(_CLSID_ENUMERADOR), None, _CLSCTX_ALL, byref(_IID_ENUMERADOR),
                                                byref(enum))
        soltos.append(enum)
        _metodo(enum, 3, c_int, c_uint, POINTER(c_void_p))(_CAPTURA, _ATIVOS, byref(col))   # EnumAudioEndpoints
        soltos.append(col)
        _metodo(col, 3, POINTER(c_uint))(byref(n))                                           # GetCount
        for i in range(n.value):
            dev, mgr, sessoes, k = c_void_p(), c_void_p(), c_void_p(), c_int()
            _metodo(col, 4, c_uint, POINTER(c_void_p))(i, byref(dev))                        # Item
            soltos.append(dev)
            _metodo(dev, 3, POINTER(_GUID), c_uint, c_void_p, POINTER(c_void_p))(           # Activate
                byref(_IID_SESSOES), _CLSCTX_ALL, None, byref(mgr))
            soltos.append(mgr)
            _metodo(mgr, 5, POINTER(c_void_p))(byref(sessoes))                               # GetSessionEnumerator
            soltos.append(sessoes)
            _metodo(sessoes, 3, POINTER(c_int))(byref(k))                                    # GetCount
            for j in range(k.value):
                ctl, estado = c_void_p(), c_int()
                _metodo(sessoes, 4, c_int, POINTER(c_void_p))(j, byref(ctl))                # GetSession
                soltos.append(ctl)
                _metodo(ctl, 3, POINTER(c_int))(byref(estado))                               # GetState
                if estado.value == _SESSAO_ATIVA:
                    return True
        return False
    except OSError:
        return None
    finally:
        for o in reversed(soltos):
            _soltar(o)


# ---------- notificação nova: o Windows guarda cada uma num banco SQLite do usuário ----------
_BANCO = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\Windows\Notifications\wpndatabase.db")


def ultima_notificacao():
    """Maior Id das notificações (toast) do Windows; um número maior = chegou notificação. None se não leu."""
    try:
        c = sqlite3.connect(Path(_BANCO).as_uri() + "?mode=ro", uri=True, timeout=0.5)
        try:
            return c.execute("SELECT max(Id) FROM Notification WHERE Type = 'toast'").fetchone()[0] or 0
        finally:
            c.close()
    except sqlite3.Error:
        return None
