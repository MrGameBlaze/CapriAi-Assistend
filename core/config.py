"""Modo actual (PC o llamada), órdenes de cambio de modo y búsqueda de dispositivos de audio."""
import os
import re
import unicodedata

from ajustes import A
from core.persona import PERSONA

# Por dónde habla Capri durante una llamada (en modo PC usa SALIDA_PC)
SALIDA_LLAMADA = A.salida_llamada
SALIDA_PC = A.salida_pc
ENTRADA = A.entrada
ENTRADA_LLAMADA = A.entrada_llamada

# Estado en marcha; empieza en llamada con CAPRI_LLAMADA=1
llamada = A.llamada

_ENTRAR = re.compile(
    r"(habla (por|en) (el )?(discord|la llamada)|"
    r"(pasa|pasate|entra|metete|unete|conectate|vete) (a|en) la llamada|"
    r"(activa (el )?)?modo (llamada|discord))"
)
_SALIR = re.compile(
    r"((sal|salte|salgase) de (la llamada|discord)|(deja|abandona|termina) la llamada|"
    r"(vuelve|regresa|volve) (a|al) (la )?(pc|computadora|compu|modo normal)|"
    r"(vuelve|regresa) (conmigo|aqui)|(activa (el )?)?modo (normal|pc))"
)


def orden_de_modo(texto):
    """'llamada', 'pc' o None. La frase entera debe ser la orden."""
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    plano = " ".join(re.sub(r"[^a-z ]", " ", plano).split())
    plano = " ".join(re.sub(r"\b(" + PERSONA.patron + r"|oye|ok|vale|ahora|ya|por favor|porfa)\b", " ", plano).split())
    if _ENTRAR.fullmatch(plano):
        return "llamada"
    if _SALIR.fullmatch(plano):
        return "pc"
    return None


def dispositivo(nombre, tipo):
    """Número del dispositivo de sounddevice cuyo nombre contiene el texto. tipo: input u output."""
    if not nombre:
        return None
    import sounddevice as sd

    for numero, d in enumerate(sd.query_devices()):
        if nombre.lower() in d["name"].lower() and d[f"max_{tipo}_channels"] > 0:
            return numero
    # Mejor fallar que sonar o escuchar por el dispositivo equivocado
    raise ValueError(f"No encuentro el dispositivo de audio '{nombre}'. Revisa el .env.")


def verificar_audio():
    """Comprueba de una vez todos los dispositivos del .env. Devuelve (graves, avisos)."""
    graves, avisos = [], []
    for nombre, tipo, destino in [
        (ENTRADA, "input", graves), (SALIDA_PC, "output", graves),
        (SALIDA_LLAMADA, "output", avisos), (ENTRADA_LLAMADA, "input", avisos),
    ]:
        try:
            dispositivo(nombre, tipo)
        except ValueError as e:
            destino.append(str(e))
    return graves, avisos
