"""Registro de herramientas: nombre, función, esquema para la IA y modos permitidos."""
from dataclasses import dataclass
from typing import Callable

from herramientas import politicas


@dataclass(frozen=True)
class Herramienta:
    nombre: str
    funcion: Callable
    esquema: dict
    modos: tuple


class Registro:
    def __init__(self):
        self._herramientas = {}

    def registrar(self, nombre, funcion, esquema):
        """Los modos permitidos los decide politicas.py, no quien registra."""
        if nombre in self._herramientas:
            raise ValueError(f"La herramienta '{nombre}' ya está registrada.")
        if esquema.get("function", {}).get("name") != nombre:
            raise ValueError(f"El esquema de '{nombre}' no coincide con su nombre.")
        self._herramientas[nombre] = Herramienta(nombre, funcion, esquema, politicas.modos_de(nombre))

    def obtener(self, nombre):
        return self._herramientas.get(nombre)

    def permitida(self, nombre, modo):
        h = self._herramientas.get(nombre)
        return h is not None and modo in h.modos

    def nombres(self, modo):
        return [n for n, h in self._herramientas.items() if modo in h.modos]

    def esquemas(self, modo):
        """Lo que se le enseña a la IA: solo las herramientas del modo."""
        return [h.esquema for h in self._herramientas.values() if modo in h.modos]
