"""Ejecuta las herramientas que pide la IA, respetando el modo actual."""
import inspect
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from herramientas import politicas

_SECUENCIALES = ("hacer_clic", "escribir_texto")


def _ayuda(herramienta):
    """'Parámetros: nombre (obligatorio), carpeta.' a partir del esquema."""
    parametros = herramienta.esquema["function"]["parameters"]
    obligatorios = set(parametros.get("required", []))
    nombres = [p + (" (obligatorio)" if p in obligatorios else "") for p in parametros.get("properties", {})]
    return "Parámetros: " + (", ".join(nombres) if nombres else "ninguno") + "."


class Despachador:
    def __init__(self, registro, modo, pausa=time.sleep):
        self.registro = registro
        self.modo = modo      # función sin argumentos que devuelve "pc" o "llamada"
        self._pausa = pausa
        self.texto = ""       # lo último que dijo el usuario

    def nuevo_turno(self, texto):
        self.texto = texto

    def ejecutar(self, llamada):
        """Ejecuta una petición de herramienta y devuelve el resultado como texto."""
        nombre = llamada.function.name
        logging.info("Acción: %s %s", nombre, llamada.function.arguments)
        modo = self.modo()
        if not self.registro.permitida(nombre, modo):
            logging.warning("Acción bloqueada en modo %s: %s", modo, nombre)
            return "Error: esa acción no está disponible."
        if not politicas.ordenada(nombre, self.texto):
            logging.warning("Acción sin orden explícita del usuario: %s", nombre)
            return ("Error: solo puedo usar esa acción si el usuario lo pide expresamente "
                    "(por ejemplo, 'recuerda que...' u 'olvida lo de...').")
        try:
            argumentos = json.loads(llamada.function.arguments or "{}")
            herramienta = self.registro.obtener(nombre)
            try:
                inspect.signature(herramienta.funcion).bind(**argumentos)
            except TypeError:
                return f"Error: argumentos no válidos para {nombre}. {_ayuda(herramienta)}"
            return str(herramienta.funcion(**argumentos))
        except Exception as e:
            logging.exception("Error en acción %s", nombre)
            return f"Error: {e}"

    def ejecutar_todas(self, llamadas):
        """{id de la petición: resultado}. Normales en paralelo; ver_pantalla después de ellas;
        si hay clics o escritura, todo en orden y con pausas."""
        normales = [l for l in llamadas if l.function.name != "ver_pantalla"]
        pantalla = [l for l in llamadas if l.function.name == "ver_pantalla"]
        resultados = {}
        if any(l.function.name in _SECUENCIALES for l in llamadas):
            for l in llamadas:
                resultados[l.id] = self.ejecutar(l)
                self._pausa(1.5 if l.function.name.startswith("abrir") else 0.3)
            return resultados
        if normales:
            with ThreadPoolExecutor(max_workers=len(normales)) as pool:
                for l, r in zip(normales, pool.map(self.ejecutar, normales)):
                    resultados[l.id] = r
            if pantalla:
                self._pausa(1.5)
        for l in pantalla:
            resultados[l.id] = self.ejecutar(l)
        return resultados
