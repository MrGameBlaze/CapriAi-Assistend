import asyncio
from contextlib import ExitStack
import hashlib
import logging
import os
import tempfile
import uuid

import edge_tts
import pygame
import sounddevice as sd
from fishaudio import FishAudio, TTSConfig

from ajustes import A
from core import avatar, config
from core.habla import para_voz
from core.persona import PERSONA

FISH_VOZ_ID = PERSONA.voz_fish      # vacío = solo voz de respaldo
VOZ_RESPALDO = PERSONA.voz_edge
MAX_FALLOS_FISH = 2

_fish = FishAudio() if A.fish_clave and FISH_VOZ_ID else None
_fallos_fish = 0

async def _generar_edge(texto, ruta):
    await edge_tts.Communicate(texto, VOZ_RESPALDO, rate="+8%").save(ruta)


FS = 24000
PREVIO = FS // 2          # bytes (0,25 s) que se juntan antes de empezar, para evitar cortes
CACHE = os.path.join(tempfile.gettempdir(), "jarvis_cache")


def _reproducir_pcm(trozos):
    """Reproduce audio PCM de 16 bits según llega y devuelve todo lo recibido."""
    total, pendiente = bytearray(), bytearray()
    with ExitStack() as pila:
        salidas = [
            pila.enter_context(sd.RawOutputStream(
                samplerate=FS, channels=1, dtype="int16",
                device=config.dispositivo(nombre, "output")))
            for nombre in _salidas()
        ]

        def escribir(datos):
            for s in salidas:
                s.write(datos)

        sonando = False
        for trozo in trozos:
            total += trozo
            pendiente += trozo
            if sonando or len(pendiente) >= PREVIO:
                sonando = True
                avatar.hablando(True)
                par = len(pendiente) // 2 * 2
                escribir(bytes(pendiente[:par]))
                del pendiente[:par]
        par = len(pendiente) // 2 * 2
        if par:
            avatar.hablando(True)
            escribir(bytes(pendiente[:par]))
    return bytes(total)



def _hablar_fish(texto):
    """True si Fish Audio (o su copia guardada) llegó a sonar."""
    global _fish, _fallos_fish
    clave = hashlib.sha1(f"{FISH_VOZ_ID}|{texto}".encode()).hexdigest()
    copia = os.path.join(CACHE, clave + ".pcm")
    if os.path.isfile(copia):
        with open(copia, "rb") as f:
            _reproducir_pcm([f.read()])
        return True
    if not _fish:
        return False
    empezado = False

    def _recibir():
        nonlocal empezado
        datos = {"text": texto, "model": "s2.1-pro-free", "format": "pcm",
                 "latency": "balanced", "config": TTSConfig(sample_rate=FS)}
        if FISH_VOZ_ID:
            datos["reference_id"] = FISH_VOZ_ID
        for trozo in _fish.tts.stream(**datos):
            empezado = True
            yield trozo

    try:
        audio = _reproducir_pcm(_recibir())
        if not audio:
            raise RuntimeError("no llegó audio")
        _fallos_fish = 0
        if len(texto) <= 80:  # las frases cortas se repiten: guardarlas
            os.makedirs(CACHE, exist_ok=True)
            with open(copia, "wb") as f:
                f.write(audio)
        return True
    except Exception as e:
        _fallos_fish += 1
        motivo = f"{type(e).__name__}: {str(e)[:200]}"
        logging.warning("Fish Audio falló: %s", motivo)
        print(f"(Fish Audio falló: {motivo})")
        if _fallos_fish >= MAX_FALLOS_FISH:
            print("(Fish Audio desactivado hasta reiniciar)")
            _fish = None
        return empezado  # si ya sonó una parte, no repetir con la otra voz


def _salidas():
    """Modo PC: solo tus audífonos. En llamada: el cable de Discord y tus audífonos."""
    if config.llamada:
        return [config.SALIDA_LLAMADA, config.SALIDA_PC]
    return [config.SALIDA_PC]


def _iniciar_mixer():
    """La voz de respaldo también debe salir por el dispositivo elegido."""
    pygame.mixer.init()
    buscado = _salida().lower()
    if not buscado:
        return
    from pygame._sdl2.audio import get_audio_device_names

    nombre = next((n for n in get_audio_device_names(False) if buscado in n.lower()), None)
    if nombre:
        pygame.mixer.quit()
        pygame.mixer.init(devicename=nombre)


def hablar(texto):
    texto = para_voz(texto)
    if not texto:
        return
    try:
        _sonar(texto)
    finally:
        avatar.hablando(False)


def _sonar(texto):
    if _hablar_fish(texto):
        return
    ruta = os.path.join(tempfile.gettempdir(), f"jarvis_voz_{uuid.uuid4().hex}.mp3")
    try:
        asyncio.run(_generar_edge(texto, ruta))
        # Se pasa a PCM para salir por las mismas salidas que la voz principal
        pygame.mixer.init(frequency=FS, size=-16, channels=1, allowedchanges=0)
        crudo = pygame.mixer.Sound(ruta).get_raw()
        pygame.mixer.quit()
        _reproducir_pcm([crudo])
    finally:
        try:
            os.remove(ruta)
        except OSError:
            pass
