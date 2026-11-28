import os
import shutil
import unicodedata
from functools import lru_cache

APPS = {
    "calculadora": "calc.exe",
    "bloc de notas": "notepad.exe",
    "explorador": "explorer.exe",
    "explorador de archivos": "explorer.exe",
    "explorer": "explorer.exe",
    "paint": "mspaint.exe",
}

CARPETAS_ACCESOS = [
    os.path.join(os.path.expanduser("~"), "Desktop"),
    os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop"),
    os.path.join(os.path.expanduser("~"), "OneDrive", "Escritorio"),
    r"C:\Users\Public\Desktop",
    os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
    r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
]


def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower().strip()


_PROFUNDIDAD_ESCRITORIO = 2   # el escritorio y una subcarpeta: no entrar en proyectos ni juegos enormes
_PROFUNDIDAD_MENU = 4


def _profundidad(carpeta):
    return _PROFUNDIDAD_MENU if "start menu" in carpeta.lower() else _PROFUNDIDAD_ESCRITORIO


def _recorrer(carpeta, profundidad):
    """Como os.walk, pero sin bajar más de 'profundidad' niveles. Devuelve (carpeta, archivos)."""
    nivel_base = carpeta.rstrip("\\/").count(os.sep)
    for raiz, subcarpetas, archivos in os.walk(carpeta):
        if raiz.count(os.sep) - nivel_base + 1 >= profundidad:
            subcarpetas[:] = []
        yield raiz, archivos


def _buscar_acceso(nombre):
    candidatos = []
    for carpeta in CARPETAS_ACCESOS:
        for raiz, archivos in _recorrer(carpeta, _profundidad(carpeta)):
            for archivo in archivos:
                base, extension = os.path.splitext(archivo)
                base = _normalizar(base)
                if extension.lower() not in (".lnk", ".url") or nombre not in base:
                    continue
                if "uninstall" in base or "desinstalar" in base:
                    continue
                candidatos.append((len(base), os.path.join(raiz, archivo)))
    # El nombre más corto es el más parecido a lo pedido
    return min(candidatos)[1] if candidatos else None


@lru_cache(maxsize=1)
def nombres_de_escritorio(limite=30):
    """Nombres de los accesos directos del escritorio: ayudan a Whisper con nombres raros."""
    nombres = []
    for carpeta in CARPETAS_ACCESOS:
        if "start menu" in carpeta.lower():
            continue
        for _, archivos in _recorrer(carpeta, _PROFUNDIDAD_ESCRITORIO):
            for archivo in archivos:
                base, extension = os.path.splitext(archivo)
                plano = _normalizar(base)
                if (extension.lower() in (".lnk", ".url") and base not in nombres
                        and "uninstall" not in plano and "desinstalar" not in plano):
                    nombres.append(base)
    return tuple(nombres[:limite])


def abrir_app(nombre: str) -> str:
    """Abre un programa de Windows o un acceso directo por su nombre (brave, calculadora, spotify, etc.)."""
    clave = _normalizar(nombre)
    if not clave:
        return "Error: no me dijiste qué aplicación abrir."
    ruta = APPS.get(clave) or _buscar_acceso(clave) or shutil.which(clave)
    if not ruta:
        return f"No encontré ninguna aplicación llamada {nombre}."
    os.startfile(ruta)
    return f"Abriendo {nombre}."
