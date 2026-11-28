import time

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

from ajustes import A
from core import avatar, config
from acciones.apps import nombres_de_escritorio
from core.memoria import palabras
from core.persona import PERSONA

DEPURAR = A.depurar

FS = 16000
BLOQUE = 0.1
UMBRAL_MIN = A.umbral_min
UMBRAL_MAX = A.umbral_max
SILENCIO_FIN = A.silencio_fin
ESPERA_MAX = A.espera_max
FRASE_MAX = A.frase_max
VOZ_MIN = A.voz_min

modelo = WhisperModel(A.whisper_modelo, device=A.whisper_dispositivo,
                      compute_type="float16" if A.whisper_dispositivo == "cuda" else "int8",
                      cpu_threads=A.whisper_hilos)

_APPS = " ".join(nombres_de_escritorio()) if A.hotwords_apps else ""

ALUCINACIONES = ("gracias por ver", "suscríbete", "subtítulos", "amara.org")


def _barra(nivel, umbral, estado):
    # Barra de volumen: la "|" marca el umbral que hay que superar.
    ancho = 30
    escala = max(umbral * 3, 0.001)
    llena = min(int(nivel / escala * ancho), ancho)
    pos = min(int(umbral / escala * ancho), ancho - 1)
    barra = ["#" if i < llena else "-" for i in range(ancho)]
    barra[pos] = "|"
    print(f"\r  [{''.join(barra)}] nivel {nivel:.3f} / umbral {umbral:.3f}  {estado:<22}",
          end="", flush=True)


origen = "dueno"    # de dónde vino la última frase: "dueno" o "llamada"
despierta = lambda: True   # main.py lo reemplaza: ¿está atenta ahora (activación)?


def _fuentes():
    """Siempre tu micrófono; en llamada, además, el audio de Discord."""
    fuentes = [("dueno", config.ENTRADA)]
    if config.llamada and config.ENTRADA_LLAMADA:
        fuentes.append(("llamada", config.ENTRADA_LLAMADA))
    return fuentes


def _grabar():
    global origen
    n = int(FS * BLOQUE)
    abiertas = []
    try:
        for quien, nombre in _fuentes():
            s = sd.InputStream(samplerate=FS, channels=1, dtype="float32", blocksize=n,
                               device=config.dispositivo(nombre, "input"))
            s.start()
            abiertas.append({"quien": quien, "s": s, "previo": []})
        for f in abiertas:
            ruido = float(np.sqrt(np.mean(f["s"].read(n * 5)[0] ** 2)))
            f["umbral"] = min(max(UMBRAL_MIN, ruido * 3), UMBRAL_MAX)
            if DEPURAR:
                print(f"  (ruido {f['quien']}: {ruido:.3f}, umbral: {f['umbral']:.3f})")
        avatar.estado("escuchando" if despierta() else "reposo")

        # Esperar a que alguien hable. Tu micrófono se revisa primero
        activa, espera = None, 0.0
        while activa is None:
            for f in abiertas:
                datos = f["s"].read(n)[0][:, 0]
                f["previo"] = (f["previo"] + [datos])[-5:]
                if activa is None and float(np.sqrt(np.mean(datos ** 2))) > f["umbral"]:
                    activa = f
            espera += BLOQUE
            if activa is None and espera >= ESPERA_MAX:
                if DEPURAR:
                    print("\n  (no detecté voz en 10 s)")
                return None

        origen = activa["quien"]
        umbral, voz = activa["umbral"], activa["previo"][:]
        silencio, bloques_voz = 0.0, 1
        while silencio < SILENCIO_FIN and len(voz) * BLOQUE < FRASE_MAX:
            datos = activa["s"].read(n)[0][:, 0]
            nivel = float(np.sqrt(np.mean(datos ** 2)))
            if DEPURAR:
                _barra(nivel, umbral, f"grabando ({origen})")
            voz.append(datos)
            if nivel > umbral:
                bloques_voz += 1
                silencio = 0.0
            else:
                silencio += BLOQUE
    finally:
        for f in abiertas:
            f["s"].close()
    if DEPURAR:
        print(f"\n  (voz captada: {bloques_voz * BLOQUE:.1f}s de {len(voz) * BLOQUE:.1f}s grabados)")
    if bloques_voz * BLOQUE < VOZ_MIN:
        if DEPURAR:
            print("  (muy corto, descartado)")
        return None
    return np.concatenate(voz)


def _escuchar():
    audio = _grabar()
    if audio is None:
        return ""
    pico = float(np.max(np.abs(audio)))
    if pico > 0:
        audio = audio * min(0.9 / pico, 10.0)
    t0 = time.time()
    segmentos, _ = modelo.transcribe(
        audio,
        language="es",
        vad_filter=True,
        beam_size=1,
        condition_on_previous_text=False,
        no_speech_threshold=0.6,
        hotwords=f"{PERSONA.nombre} hey {PERSONA.nombre} oye {PERSONA.nombre} Brave {palabras()} {_APPS}".strip(),
    )
    texto = " ".join(s.text for s in segmentos).strip()
    if DEPURAR:
        print(f"  (transcripción: {time.time() - t0:.1f}s)")
    if any(a in texto.lower() for a in ALUCINACIONES) or texto.lower().strip(" .¡!♪") == "música":
        return ""
    return texto


def escuchar():
    texto = ""
    try:
        texto = _escuchar()
        return texto
    finally:  # si no se entendió nada, el avatar vuelve al reposo
        if not texto:
            avatar.estado("reposo")