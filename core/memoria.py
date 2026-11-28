"""Memoria local de Jarvis: lo que le pides recordar y las frases que repites."""
import json
import os
import re
import threading
import unicodedata

RUTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "memoria.json")
MIN_VECES = 3       # repeticiones para considerar una frase habitual
MAX_FRASES = 200
_SECRETO = re.compile(r"contrasena|password|clave|token|api.?key|tarjeta|\bpin\b|\d{8,}")
_candado = threading.Lock()


def _plano(texto):
    sin = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", sin).split())


def _cargar():
    try:
        with open(RUTA, encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        datos = {}
    except (OSError, ValueError):
        # Archivo dañado: se aparta para no perderlo al guardar
        try:
            os.replace(RUTA, RUTA + ".roto")
        except OSError:
            pass
        datos = {}
    datos.setdefault("notas", [])
    datos.setdefault("frases", {})
    return datos


def _guardar(datos):
    with open(RUTA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    os.replace(RUTA + ".tmp", RUTA)


def recordar(dato: str) -> str:
    """Guarda algo que el usuario quiere que se recuerde."""
    dato = dato.strip()
    if not dato:
        return "Error: no hay nada que recordar."
    if _SECRETO.search(_plano(dato)):
        return "Error: no guardo contraseñas, claves ni números sensibles."
    with _candado:
        datos = _cargar()
        if dato not in datos["notas"]:
            datos["notas"] = (datos["notas"] + [dato])[-40:]
            _guardar(datos)
    return f"Anotado: {dato}"


def olvidar(texto: str) -> str:
    """Borra notas y frases aprendidas que contengan el texto."""
    buscado = _plano(texto)
    if len(buscado) < 3:
        return "Error: dime con más detalle qué olvidar."
    with _candado:
        datos = _cargar()
        notas = [n for n in datos["notas"] if buscado not in _plano(n)]
        frases = {k: v for k, v in datos["frases"].items() if buscado not in k}
        total = len(datos["notas"]) - len(notas) + len(datos["frases"]) - len(frases)
        _guardar({"notas": notas, "frases": frases})
    return f"Olvidado ({total})." if total else "No tenía nada sobre eso."


def aprender(texto, acciones):
    """Cuenta qué acciones siguieron a una frase. acciones = [(nombre, argumentos_json)]."""
    frase = _plano(texto)
    if not frase or len(frase) > 80 or _SECRETO.search(frase):
        return
    hecho = " y ".join(f"{n} {a}" for n, a in acciones)
    with _candado:
        datos = _cargar()
        anterior = datos["frases"].pop(frase, None)
        veces = anterior["veces"] + 1 if anterior and anterior["accion"] == hecho else 1
        datos["frases"][frase] = {"accion": hecho, "veces": veces}
        while len(datos["frases"]) > MAX_FRASES:  # se va la menos usada
            del datos["frases"][min(datos["frases"], key=lambda k: datos["frases"][k]["veces"])]
        _guardar(datos)


def _habituales(datos):
    usadas = [(k, v) for k, v in datos["frases"].items() if v["veces"] >= MIN_VECES]
    return sorted(usadas, key=lambda par: -par[1]["veces"])[:15]


def resumen():
    """Texto que se añade a las instrucciones del modelo."""
    datos = _cargar()
    partes = []
    if datos["notas"]:
        partes.append("Cosas que el usuario te pidió recordar:\n- " + "\n- ".join(datos["notas"]))
    habituales = _habituales(datos)
    if habituales:
        partes.append(
            "Frases habituales del usuario y lo que suelen significar:\n"
            + "\n".join(f'- "{k}": {v["accion"]}' for k, v in habituales)
        )
    return "\n\n" + "\n\n".join(partes) if partes else ""


def palabras():
    """Vocabulario frecuente, para ayudar a Whisper a reconocerlo."""
    vistas = []
    for frase, _ in _habituales(_cargar()):
        vistas += [p for p in frase.split() if len(p) > 3 and p not in vistas]
    return " ".join(vistas[:20])
