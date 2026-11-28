"""Catálogo real de Capri: arma el registro con las acciones existentes."""
from acciones.pantalla import ver_llamada
from acciones.registro import FUNCIONES, HERRAMIENTAS
from core import config
from herramientas import politicas
from herramientas.despachador import Despachador
from herramientas.registro import Registro

_VER_LLAMADA = {
    "type": "function",
    "function": {
        "name": "ver_llamada",
        "description": "Mira Discord para saber quién está conectado a la llamada y quién habla ahora.",
        "parameters": {"type": "object", "properties": {}},
    },
}


def _construir():
    registro = Registro()
    funciones = {**FUNCIONES, "ver_llamada": ver_llamada}
    for esquema in [*HERRAMIENTAS, _VER_LLAMADA]:
        nombre = esquema["function"]["name"]
        if nombre not in funciones:
            raise RuntimeError(f"La herramienta '{nombre}' tiene esquema pero no función.")
        registro.registrar(nombre, funciones[nombre], esquema)
    faltan = politicas.EN_LLAMADA - set(registro.nombres(politicas.PC))
    if faltan:
        raise RuntimeError(f"politicas.py permite en llamada herramientas que no existen: {sorted(faltan)}")
    return registro


REGISTRO = _construir()


def modo_actual():
    return politicas.LLAMADA if config.llamada else politicas.PC


DESPACHADOR = Despachador(REGISTRO, modo_actual)
