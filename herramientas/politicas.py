"""Qué puede hacer Capri en cada modo. Es el ÚNICO sitio donde se decide.

En llamada hablan otras personas, así que solo se permite lo que no toca el equipo ni
los datos del usuario. Una herramienta nueva nace solo para el modo PC; para abrirla
a la llamada hay que añadirla aquí a propósito.
"""
import re
import unicodedata

PC = "pc"
LLAMADA = "llamada"
MODOS = (PC, LLAMADA)

# Herramientas permitidas en llamada (lista cerrada)
EN_LLAMADA = frozenset({"hora_actual", "ver_llamada"})


def modos_de(nombre):
    """Modos en los que está permitida la herramienta."""
    return MODOS if nombre in EN_LLAMADA else (PC,)


# Herramientas que solo se ejecutan si el usuario las pide con palabras claras. Así la IA no guarda
# ni borra recuerdos por su cuenta a partir de una frase mal transcrita.
_ORDEN_EXPLICITA = {
    "recordar": re.compile(r"\b(recuerd\w*|record\w*|acuerd\w*|anota\w*|apunta\w*|memoriza\w*|aprende\w*|"
                           r"no olvides|ten en cuenta|guarda\w* (esto|eso|que|lo))\b"),
    "olvidar": re.compile(r"\b(olvid\w*|borra\w*|elimina\w*|quita\w*)\b"),
}


def plano(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def ordenada(nombre, texto_usuario):
    """True si la herramienta no exige orden explícita, o si la frase del usuario la contiene."""
    regla = _ORDEN_EXPLICITA.get(nombre)
    return True if regla is None else bool(regla.search(plano(texto_usuario)))
