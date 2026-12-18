"""Avisos do C.Y.N.I.C. para a interface (todas as abas abertas) e por voz.

Qualquer thread pode chamar avisar(); se nenhuma interface estiver aberta,
o aviso fica guardado e aparece quando ela conectar.
"""
import asyncio
import threading

_conexoes = set()
_pendentes = []
_trava = threading.Lock()
_loop = None
_falar = None  # função registrada pelo main.py que coloca o texto na fila de voz


def configurar(loop, falar):
    global _loop, _falar
    _loop = loop
    _falar = falar


async def conectar(websocket):
    with _trava:
        _conexoes.add(websocket)
        pendentes = list(_pendentes)
        _pendentes.clear()
    for msg in pendentes:
        try:
            await websocket.send_json(msg)
        except Exception:
            pass


def desconectar(websocket):
    with _trava:
        _conexoes.discard(websocket)


def enviar_interface(msg):
    """Manda um dicionário JSON para todas as interfaces abertas (ou guarda para depois)."""
    with _trava:
        alvos = list(_conexoes)
        if not alvos or _loop is None:
            _pendentes.append(msg)
            del _pendentes[:-20]
            return
    for ws in alvos:
        try:
            asyncio.run_coroutine_threadsafe(ws.send_json(msg), _loop)
        except Exception:
            pass


def falar(texto):
    if _falar and texto:
        _falar(texto)


def avisar(msg, fala=None):
    enviar_interface(msg)
    falar(fala)
