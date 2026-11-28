"""Detecta si suena música en la PC y se lo avisa al avatar (avatar.musica(True/False)).

Mide el volumen real de cada aplicación que reproduce audio en Windows (pycaw).
Ignora a Capri misma (su propio proceso), a Discord y cualquier cosa mientras ella habla,
para que su voz o la llamada no cuenten como música. En modo llamada no hace nada.

Instalar:  pip install pycaw comtypes
Apagar:    CAPRI_MUSICA=0 en el .env
"""
import logging
import os
import threading
import time

from core import avatar, config

UMBRAL = 0.02          # pico mínimo (0 a 1) para considerar que algo suena
ENCENDER = 3           # lecturas seguidas con sonido antes de activar
APAGAR = 6             # lecturas seguidas sin sonido antes de desactivar
PERIODO = 0.5          # segundos entre lecturas
IGNORAR = ("discord", "capri", "jarvis")   # nombres de proceso que no cuentan como música

_hilo = None
_parar = threading.Event()


def _hay_sonido(AudioUtilities, IAudioMeterInformation, mi_pid):
    for sesion in AudioUtilities.GetAllSessions():
        proceso = sesion.Process
        if proceso is None or proceso.pid == mi_pid:
            continue
        try:
            nombre = proceso.name().lower()
            if any(n in nombre for n in IGNORAR):
                continue
            medidor = sesion._ctl.QueryInterface(IAudioMeterInformation)
            if medidor.GetPeakValue() > UMBRAL:
                return True
        except Exception:
            continue   # la app se cerró a mitad de lectura
    return False


def _bucle():
    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
    except ImportError:
        logging.warning("Sin pycaw: no detecto música. Instala: pip install pycaw comtypes")
        return
    comtypes.CoInitialize()
    mi_pid = os.getpid()
    sonando = False
    seguidas = 0   # lecturas seguidas que contradicen el estado actual
    try:
        while not _parar.is_set():
            time.sleep(PERIODO)
            if config.llamada or avatar._hablando.is_set():
                if sonando:
                    sonando = False
                    avatar.musica(False)
                seguidas = 0
                continue
            try:
                oye = _hay_sonido(AudioUtilities, IAudioMeterInformation, mi_pid)
            except Exception:
                logging.exception("Error leyendo el audio del sistema")
                time.sleep(3)
                continue
            seguidas = seguidas + 1 if oye != sonando else 0
            if seguidas >= (ENCENDER if oye else APAGAR):
                sonando, seguidas = oye, 0
                avatar.musica(sonando)
    finally:
        avatar.musica(False)
        comtypes.CoUninitialize()


def iniciar():
    global _hilo
    if os.getenv("CAPRI_MUSICA", "1").strip().lower() in ("0", "false", "no", "off"):
        return
    _hilo = threading.Thread(target=_bucle, daemon=True, name="musica")
    _hilo.start()


def detener():
    _parar.set()