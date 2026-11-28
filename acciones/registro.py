from acciones.apps import abrir_app
from acciones.archivos import (abrir_ruta, buscar_archivos, copiar, crear_archivo,
                              crear_carpeta, eliminar, leer_archivo, listar_carpeta, mover)
from acciones.sistema import hora_actual
from acciones.volumen import bajar_volumen, silenciar, subir_volumen
from acciones.web import abrir_sitio, buscar_en_web
from acciones.pantalla import ver_pantalla
from core.memoria import olvidar, recordar
from acciones.archivos import editar_archivo
from acciones.control import escribir_texto, hacer_clic
from acciones.ventanas import cerrar_app

FUNCIONES = {
    "abrir_sitio": abrir_sitio,
    "ver_pantalla": ver_pantalla,    
    "abrir_app": abrir_app,
    "subir_volumen": subir_volumen,
    "bajar_volumen": bajar_volumen,
    "silenciar": silenciar,
    "buscar_en_web": buscar_en_web,
    "hora_actual": hora_actual,
    **{f.__name__: f for f in (listar_carpeta, buscar_archivos, abrir_ruta, leer_archivo,
                               crear_carpeta, crear_archivo, mover, copiar, eliminar)},
}


def _herramienta(nombre, descripcion, propiedades=None, requeridos=None):
    return {
        "type": "function",
        "function": {
            "name": nombre,
            "description": descripcion,
            "parameters": {
                "type": "object",
                "properties": propiedades or {},
                "required": requeridos or [],
            },
        },
    }


HERRAMIENTAS = [
    _herramienta(
        "abrir_app",
        "Abre un programa de Windows (calculadora, bloc de notas, explorador, chrome, paint).",
        {"nombre": {"type": "string", "description": "Nombre del programa"}},
        ["nombre"],
    ),
    _herramienta(
        "subir_volumen",
        "Sube el volumen del sistema. Cada paso equivale a 2%.",
        {"pasos": {"type": "integer", "description": "Cantidad de pasos, por defecto 5"}},
    ),
    _herramienta(
        "bajar_volumen",
        "Baja el volumen del sistema. Cada paso equivale a 2%.",
        {"pasos": {"type": "integer", "description": "Cantidad de pasos, por defecto 5"}},
    ),
    _herramienta(
        "abrir_sitio",
        "Abre directamente una página web conocida (youtube, whatsapp, claude, gmail, github...) sin buscar.",
        {"sitio": {"type": "string", "description": "Nombre de la página o dirección"}},
        ["sitio"],
    ),
    _herramienta("silenciar", "Silencia o reactiva el sonido del sistema."),
    _herramienta(
        "buscar_en_web",
        "Busca algo en Google. Solo cuando el usuario pide buscar o investigar algo.",
        {"consulta": {"type": "string", "description": "Texto a buscar"}},
        ["consulta"],
    ),
    _herramienta("hora_actual", "Devuelve la fecha y hora actuales."),
    _herramienta(
        "ver_pantalla",
        "Toma una captura de la pantalla del usuario y la describe o responde una pregunta sobre ella.",
        {"pregunta": {"type": "string", "description": "Qué quiere saber de la pantalla"}},
    ),    
]

_RUTA = {"type": "string", "description": "Ruta, por ejemplo descargas/fotos, escritorio/nota.txt o una ruta completa"}
_ORIGEN_DESTINO = {"origen": _RUTA, "destino": _RUTA}

HERRAMIENTAS += [
    _herramienta("listar_carpeta", "Muestra el contenido de una carpeta.", {"ruta": _RUTA}, ["ruta"]),
    _herramienta(
        "buscar_archivos",
        "Busca archivos o carpetas por nombre en el equipo del usuario. Úsala si no sabes la ruta exacta.",
        {"nombre": {"type": "string"}, "carpeta": _RUTA},
        ["nombre"],
    ),
    _herramienta("abrir_ruta", "Abre una carpeta o un archivo (no programas).", {"ruta": _RUTA}, ["ruta"]),
    _herramienta("leer_archivo", "Lee un archivo de texto.", {"ruta": _RUTA}, ["ruta"]),
    _herramienta("crear_carpeta", "Crea una carpeta.", {"ruta": _RUTA}, ["ruta"]),
    _herramienta(
        "crear_archivo",
        "Crea un archivo de texto nuevo.",
        {"ruta": _RUTA, "contenido": {"type": "string"}},
        ["ruta"],
    ),
    _herramienta("mover", "Mueve o renombra un archivo o carpeta.", _ORIGEN_DESTINO, ["origen", "destino"]),
    _herramienta("copiar", "Copia un archivo o carpeta.", _ORIGEN_DESTINO, ["origen", "destino"]),
    _herramienta(
        "eliminar",
        "Envía un archivo o carpeta a la papelera. La primera llamada pide confirmación; "
        "cuando el usuario diga que sí, llámala otra vez con la misma ruta.",
        {"ruta": _RUTA},
        ["ruta"],
    ),
]

FUNCIONES.update(recordar=recordar, olvidar=olvidar)
HERRAMIENTAS += [
    _herramienta(
        "recordar",
        "Guarda para siempre una preferencia, un dato o lo que significa una expresión del usuario.",
        {"dato": {"type": "string"}},
        ["dato"],
    ),
    _herramienta("olvidar", "Borra de la memoria lo relacionado con un texto.", {"texto": {"type": "string"}}, ["texto"]),
]

FUNCIONES.update(editar_archivo=editar_archivo, hacer_clic=hacer_clic, escribir_texto=escribir_texto)
HERRAMIENTAS += [
    _herramienta(
        "editar_archivo",
        "Edita un archivo de texto. Con texto_viejo lo reemplaza; sin él, añade al final. "
        "Lee el archivo antes de reemplazar.",
        {"ruta": _RUTA, "texto_nuevo": {"type": "string"}, "texto_viejo": {"type": "string"}},
        ["ruta", "texto_nuevo"],
    ),
    _herramienta(
        "hacer_clic",
        "Hace clic en algo visible en la pantalla (botón, icono, pestaña, campo). Si es delicado, "
        "pide confirmación; cuando el usuario diga que sí, repite la llamada con los mismos datos.",
        {"elemento": {"type": "string", "description": "Texto visible y ubicación del elemento"},
         "doble": {"type": "boolean"}},
        ["elemento"],
    ),
    _herramienta(
        "escribir_texto",
        "Escribe texto donde está el cursor, sin pulsar Enter.",
        {"texto": {"type": "string"}},
        ["texto"],
    ),
]

FUNCIONES.update(cerrar_app=cerrar_app)
HERRAMIENTAS += [
    _herramienta(
        "cerrar_app",
        "Cierra un programa o juego abierto, como pulsar la X de su ventana. Úsala siempre para cerrar "
        "aplicaciones, en vez de hacer clic en salir. Si no se cierra, repite con forzar=true "
        "(pide confirmación al usuario).",
        {"nombre": {"type": "string", "description": "Nombre del programa o de su ventana, por ejemplo Forager"},
         "forzar": {"type": "boolean", "description": "Cierre forzado; se pierde lo no guardado"}},
        ["nombre"],
    ),
]
