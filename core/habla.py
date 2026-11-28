"""Adapta una respuesta escrita para que suene bien al leerla en voz alta."""
import re
from urllib.parse import unquote

_EXTENSIONES = {
    "txt": "de texto", "pdf": "PDF", "docx": "de Word", "doc": "de Word", "xlsx": "de Excel",
    "ods": "de hoja de cálculo", "png": "de imagen", "jpg": "de imagen", "jpeg": "de imagen",
    "mp4": "de video", "mp3": "de audio", "zip": "comprimido", "toml": "de configuración",
    "json": "de configuración",
}
_EMOJIS = re.compile("[\U00010000-\U0010ffff\u2600-\u27bf]")


def limpiar(texto):
    """Quita el formato escrito. Sirve para el globo y como base de la voz."""
    texto = _EMOJIS.sub("", texto)
    texto = re.sub(r"```.*?```", " ", texto, flags=re.S)
    texto = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)       # enlaces Markdown
    texto = re.sub(r"(?m)^\s*(?:[-*•]|\d+[.)]|#+)\s+", "", texto)  # viñetas y títulos
    texto = re.sub(r"[*`#~|]", "", texto)
    texto = re.sub(r"\s*\n+\s*", ". ", texto.strip())
    texto = re.sub(r"([.!?:;,])\.", r"\1", texto)
    return re.sub(r"\s+", " ", texto).strip()


def para_voz(texto):
    """Cambia lo que suena raro: rutas, direcciones, extensiones y símbolos."""
    texto = limpiar(texto)
    texto = re.sub(r"https?://(?:www\.)?([^/\s]+)\S*?(?=[.,;:!?]?(?:\s|$))", r"\1", texto)
    texto = re.sub(r"[A-Za-z]:\\(?:[^\\\n,;:]+\\)*", "", texto)  # C:\Users\...\  -> solo el nombre
    texto = unquote(texto)
    texto = re.sub(
        r"\b([\w-]+)\.(" + "|".join(_EXTENSIONES) + r")\b",
        lambda m: f"{m[1]}, archivo {_EXTENSIONES[m[2].lower()]},",
        texto, flags=re.I,
    )
    texto = re.sub(r"(?<=\w)_(?=\w)|_", " ", texto)
    texto = re.sub(r"\s*[()\[\]]\s*", ", ", texto)
    texto = re.sub(r"(\d)\s*%", r"\1 por ciento", texto)
    texto = texto.replace("&", " y ")
    texto = re.sub(r"\s+([,.;:!?])", r"\1", texto)
    texto = re.sub(r",(?=[.;:!?,])", "", texto)
    return re.sub(r"\s+", " ", texto).strip(" ,")