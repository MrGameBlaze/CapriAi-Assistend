"""Activación por palabra clave (wake word) para Capri.

Va ENTRE la transcripción (oido.py) y el cerebro: si Capri está "dormida",
el texto se descarta salvo que contenga "hey capri" / "oye capri" (o algo
parecido). Tras activarse queda despierta una ventana de tiempo para seguir
hablando sin repetir su nombre. Whisper sigue transcribiendo todo en local,
pero NO se llama al LLM ni a las herramientas hasta oír su nombre.

Cada fuente de audio ("dueno" = tu micrófono, "llamada" = Stereo Mix/amigos)
tiene su propia ventana, y se puede dar una distinta por fuente
(ventana_por_fuente={"llamada": 0} -> los amigos deben nombrarla cada vez).
"""
from __future__ import annotations

import difflib
import re
import time
import unicodedata
from dataclasses import dataclass, field

NOMBRE = "capri"
# Cómo suele escribir Whisper el nombre cuando se equivoca
VARIANTES = {"capri", "kapri", "capry", "cabri", "capi", "cafri", "gapri", "capris"}
PREFIJOS = {"hey", "ey", "ei", "oye", "oiga", "ok", "okay", "hola", "eh", "ah", "che"}
# Frases CORTAS que mandan a dormir (solo si la ventana está abierta)
FRASES_CIERRE = (
    "eso es todo", "ya no te necesito", "gracias capri", "muchas gracias capri",
    "descansa", "duermete", "hasta luego", "puedes dormir", "no necesito mas",
)


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni puntuación."""
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9ñ\s']", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class Resultado:
    atender: bool          # True -> pasar al cerebro
    texto: str = ""        # orden sin "hey capri"; "" = solo la llamaron
    motivo: str = ""       # dormida | palabra | ventana | cierre | ocupada | desactivada


@dataclass
class _Estado:
    hasta: float = 0.0
    abierta: bool = False


@dataclass
class Activacion:
    habilitada: bool = True
    ventana_s: float = 12.0              # tiempo despierta tras la última interacción
    ventana_por_fuente: dict = field(default_factory=dict)
    umbral: float = 0.80                 # similitud difusa del nombre (0-1)
    max_pos_nombre: int = 4              # el nombre debe estar entre las primeras N+1 palabras
    enfriamiento_s: float = 1.2          # ignora texto justo tras hablar ella
    patron: object = None                # regex opcional con variantes (PERSONA.patron)
    reloj: callable = time.monotonic
    _estados: dict = field(default_factory=dict)
    _hablando: bool = False
    _fin_habla: float = -1e9
    _ultima: str | None = None

    # --- control desde main.py -------------------------------------------
    def _ventana(self, fuente: str) -> float:
        return float(self.ventana_por_fuente.get(fuente, self.ventana_s))

    def empezo_a_hablar(self) -> None:
        self._hablando = True

    def termino_de_hablar(self, fuente: str | None = None) -> None:
        """Al acabar el TTS: renueva la ventana de quien la despertó."""
        self._hablando = False
        self._fin_habla = self.reloj()
        f = fuente or self._ultima
        est = self._estados.get(f)
        if est and est.abierta:
            est.hasta = self.reloj() + self._ventana(f)

    def dormir(self, fuente: str | None = None) -> None:
        for f in ([fuente] if fuente else list(self._estados)):
            if f in self._estados:
                self._estados[f].abierta = False

    def esta_despierta(self, fuente: str = "dueno") -> bool:
        est = self._estados.get(fuente)
        return bool(est and est.abierta and est.hasta > self.reloj())

    # --- núcleo -----------------------------------------------------------
    def _es_nombre(self, token: str) -> bool:
        if token in VARIANTES:
            return True
        if self.patron is not None and self.patron.search(token):
            return True
        return difflib.SequenceMatcher(None, token, NOMBRE).ratio() >= self.umbral

    def _buscar_nombre(self, tokens: list[str]) -> int | None:
        for i, tok in enumerate(tokens[: self.max_pos_nombre + 1]):
            if self._es_nombre(tok):
                return i
        return None

    def procesar(self, texto: str, fuente: str = "dueno") -> Resultado:
        if not self.habilitada:
            return Resultado(True, texto.strip(), "desactivada")

        ahora = self.reloj()
        if self._hablando or (ahora - self._fin_habla) < self.enfriamiento_s:
            return Resultado(False, "", "ocupada")

        norm = normalizar(texto)
        if not norm:
            return Resultado(False, "", "dormida")

        est = self._estados.setdefault(fuente, _Estado())
        if est.abierta and est.hasta <= ahora:
            est.abierta = False                      # la ventana caducó
        tokens = norm.split()

        # 1) Despedida corta: cierra si estaba despierta; si no, se ignora
        if len(tokens) <= 6 and any(f in norm for f in FRASES_CIERRE):
            if est.abierta:
                est.abierta = False
                self._ultima = fuente
                return Resultado(True, texto.strip(), "cierre")
            return Resultado(False, "", "dormida")

        # 2) ¿Dijeron su nombre? (tiene prioridad sobre la ventana)
        pos = self._buscar_nombre(tokens)
        if pos is not None:
            v = self._ventana(fuente)
            est.abierta, est.hasta = v > 0, ahora + v
            self._ultima = fuente
            return Resultado(True, self._orden(texto, pos), "palabra")

        # 3) Ventana de conversación abierta
        if est.abierta:
            est.hasta = ahora + self._ventana(fuente)
            self._ultima = fuente
            return Resultado(True, texto.strip(), "ventana")

        return Resultado(False, "", "dormida")

    @staticmethod
    def _orden(texto: str, pos_tokens: int) -> str:
        """Lo dicho tras el nombre; si no hay nada, lo dicho antes (sin 'hey/oye')."""
        palabras = re.findall(r"\S+", texto)
        vistos = -1
        for i, p in enumerate(palabras):
            vistos += len(normalizar(p).split())
            if vistos >= pos_tokens:
                despues = " ".join(palabras[i + 1:]).lstrip(" ,.:;!¡?¿-").strip()
                if despues:
                    return despues
                antes = palabras[:i]
                while antes and normalizar(antes[0]) in PREFIJOS:
                    antes = antes[1:]
                return " ".join(antes).strip(" ,.:;!¡?¿-")
        return ""