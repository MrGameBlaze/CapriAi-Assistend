import logging
import os
import random
import re
import time


import ajustes
from ajustes import A
from core.activacion import Activacion
from core.apagado import despedida, es_apagado, saludo
from core.cerebro import cambiar_modo, pensar
from core.habla import limpiar
from core.persona import AVATAR, PERSONA
from core.voz import hablar
from core import avatar, config, oido, musica

NOMBRE = re.compile(r"\b" + PERSONA.patron + r"\b", re.I)
HABLAR = A.hablar
MODO_VOZ = A.modo_voz

# Palabra de activación: solo responde si la llaman ("hey capri", "oye capri"...)

act = Activacion(
    habilitada=MODO_VOZ and A.activacion,
    ventana_s=A.ventana_s,
    ventana_por_fuente={"llamada": 0},   # tus amigos deben nombrarla cada vez
    patron=NOMBRE,
)
oido.despierta = lambda: (not act.habilitada) or act.esta_despierta("dueno")
SALUDO_LLAMADA = A.saludo_llamada or (
    f"¡Hola a todos! Soy {PERSONA.nombre}, ya estoy en la llamada. "
    f"Si me necesitan, díganme hey {PERSONA.nombre}."
)
LLAMADAS = ("¿Sí?", "Dime.", "Aquí estoy.", "¿Qué pasa?")
CIERRES = ("Vale, aquí estaré.", "Avísame si me necesitas.", "Entendido. Llámame cuando quieras.")

os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/jarvis.log",
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    encoding="utf-8",
)


def decir(texto):
    print(f"{PERSONA.nombre}:", texto)
    act.empezo_a_hablar()
    avatar.estado("reposo")
    avatar.mostrar(limpiar(texto))
    if HABLAR:
        try:
            hablar(texto)
        except Exception:
            logging.exception("Error al hablar")
    avatar.fin_de_respuesta()
    act.termino_de_hablar()   # renueva la ventana de conversación


def poner_modo(modo):
    if modo == "llamada":
        try:  # comprobar los dispositivos antes de cambiar nada
            config.dispositivo(config.SALIDA_LLAMADA, "output")
            config.dispositivo(config.ENTRADA_LLAMADA, "input")
        except ValueError as e:
            print(e)
            decir("No encuentro el dispositivo de la llamada. Me quedo aquí.")
            return
        cambiar_modo(True)
        logging.info("Modo llamada")
        print(f"(Llamada -> hablo por: {config.SALIDA_LLAMADA} | escucho: "
              f"{config.ENTRADA_LLAMADA or 'solo tu micrófono'})")
        if not config.ENTRADA_LLAMADA:
            print("(Aviso: desde aquí solo escucho tu micrófono.)")
        time.sleep(0.5)          # deja que el audio cambie de dispositivo antes de saludar
        decir(SALUDO_LLAMADA)    # sale por el cable virtual: la oyen en Discord
    else:
        cambiar_modo(False)
        logging.info("Modo PC")
        decir(PERSONA.vuelve_pc)


pendientes = ajustes.problemas(A)
if pendientes:
    raise SystemExit("No puedo arrancar:\n  - " + "\n  - ".join(pendientes))
if MODO_VOZ or HABLAR:
    graves, avisos = config.verificar_audio()
    for aviso in avisos:
        print(f"(Aviso: {aviso} Solo afecta al modo llamada.)")
    if graves:
        raise SystemExit("Audio mal configurado:\n  - " + "\n  - ".join(graves))

if AVATAR:
    avatar.iniciar()
    musica.iniciar()
if config.llamada:
    print("Modo llamada: sin acceso a la PC. Solo respondo si me nombran.")
elif act.habilitada:
    print(f'Modo espera: solo respondo si me llamas ("hey {PERSONA.nombre.lower()}").')
print(PERSONA.en_linea)
decir(saludo())
while True:
    if MODO_VOZ:
        print("Escuchando...")
        t0 = time.time()
        try:
            texto = oido.escuchar()
        except Exception as e:  # dispositivo desconectado o mal escrito
            logging.exception("Error al escuchar")
            print(f"(Error de audio: {e})")
            time.sleep(3)
            continue
        if not texto:
            continue
        print(f"(oído: {time.time() - t0:.1f}s)")
        print("Tú:", texto)
    else:
        texto = input("Tú: ").strip()
    propio = not MODO_VOZ or oido.origen == "dueno"
    if act.habilitada:
        res = act.procesar(texto, oido.origen)

        if not res.atender:
            avatar.estado("reposo")
            continue
        if res.motivo == "cierre":
            decir(random.choice(CIERRES))
            continue
        if res.motivo == "palabra" and not res.texto:
            decir(random.choice(LLAMADAS))   # solo la llamaron: espera la orden
            continue
        texto = res.texto   # la orden sin "hey capri"
    elif config.llamada and not NOMBRE.search(texto):
        avatar.estado("reposo")
        continue
    # Cambiar de modo y apagar: solo tú, nunca alguien desde la llamada
    modo = config.orden_de_modo(texto) if propio else None
    if modo:
        poner_modo(modo)
        continue
    if propio and es_apagado(texto):
        decir(despedida())
        avatar.cerrar()
        break
    if not texto:
        continue
    logging.info("Tú: %s", texto)
    avatar.estado("pensando")
    try:
        inicio = time.time()
        respuesta = pensar(texto)
        print(f"(IA: {time.time() - inicio:.1f}s)")
    except Exception as e:
        logging.exception("Error al pensar")
        print(f"(Error: {type(e).__name__}: {str(e)[:150]})")
        respuesta = "Algo se rompió en mi red neuronal. Revisa el registro."
    logging.info("%s: %s", PERSONA.nombre, respuesta)
    decir(respuesta)