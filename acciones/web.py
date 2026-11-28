import os
import subprocess
import webbrowser
from urllib.parse import quote_plus

_BRAVE_EXE = r"BraveSoftware\Brave-Browser\Application\brave.exe"
BRAVE = next(
    (
        ruta
        for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
        if os.path.isfile(ruta := os.path.join(os.environ.get(base, ""), _BRAVE_EXE))
    ),
    None,
)

SITIOS = {
    "youtube": "https://www.youtube.com",
    "whatsapp": "https://web.whatsapp.com",
    "claude": "https://claude.ai",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "chatgpt": "https://chatgpt.com",
    "openrouter": "https://openrouter.ai",
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "x": "https://x.com",
    "twitter": "https://x.com",
    "netflix": "https://www.netflix.com",
    "spotify": "https://open.spotify.com",
    "maps": "https://maps.google.com",
}


def _abrir_url(url: str) -> bool:
    """Abre la URL en Brave y, si no se puede, en el navegador predeterminado."""
    if BRAVE:
        try:
            subprocess.Popen([BRAVE, url])
            return True
        except OSError:
            pass
    return webbrowser.open(url)


def abrir_sitio(sitio: str) -> str:
    """Abre directamente una página web conocida (youtube, whatsapp, claude, gmail...) o una dirección como ejemplo.com, sin buscar."""
    clave = sitio.lower().strip()
    url = SITIOS.get(clave)
    if not url and "." in clave:
        url = clave if clave.startswith("http") else "https://" + clave
    if not url:
        return f"No conozco el sitio {sitio}."
    if not _abrir_url(url):
        return f"Error: no pude abrir {sitio} en el navegador."
    return f"Abriendo {sitio}."


def buscar_en_web(consulta: str) -> str:
    """Busca algo en Google. Usar solo cuando el usuario pide buscar algo."""
    if not _abrir_url(f"https://www.google.com/search?q={quote_plus(consulta)}"):
        return "Error: no pude abrir el navegador."
    return f"Buscando {consulta}."
