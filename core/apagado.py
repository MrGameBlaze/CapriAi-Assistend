"""Frases de inicio y apagado, y detección de la orden de apagado."""
import re
import unicodedata

from core.persona import PERSONA, despedida, saludo  # noqa: F401  (se reexportan)

# La frase ENTERA debe ser una despedida: así "apaga la música" no cierra Capri.
# Pueden encadenarse varias ("ya te puedes ir, apágate").
_UNA = (
    r"(?:salir|exit|sal|salte|salgase|vete|cierrate|apagate|apacate|desconectate|apagar|"
    r"(?:apaga|cierra|desconecta) (?:a )?" + PERSONA.patron + r"|"
    r"(?:ya )?(?:te )?puedes (?:apagarte|apagar|descansar|desconectarte|retirarte|irte|ir)|"
    r"(?:ya )?(?:vete a|ve a|a) (?:dormir|descansar)|duermete|descansa|"
    r"adios|hasta luego|hasta manana|hasta la proxima|nos vemos|chao|chau|"
    r"(?:eso es|es) todo(?: por (?:hoy|ahora))?|hemos terminado|terminamos)"
)
_ORDEN = re.compile(_UNA + r"(?: " + _UNA + r")*")
_NO_CAPRI = re.compile(r"^no " + PERSONA.patron + r"\b ?")  # "No, Capri, ya te puedes ir"
_RELLENO = re.compile(r"\b(oye|ok|okey|bueno|vale|listo|por favor|porfa|gracias|ya " + PERSONA.patron + "|" + PERSONA.patron + r"|senor)\b")


def es_apagado(texto):
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    plano = " ".join(re.sub(r"[^a-z ]", " ", plano).split())
    plano = _NO_CAPRI.sub("", plano)
    if _ORDEN.fullmatch(plano):
        return True
    limpio = " ".join(_RELLENO.sub(" ", plano).split())
    return bool(_ORDEN.fullmatch(limpio))
