"""Carpetas y archivos, limitado a la carpeta del usuario."""
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

RAIZ = Path.home().resolve()
_ALIAS = {
    "escritorio": ("Desktop", "Escritorio"),
    "documentos": ("Documents", "Documentos"),
    "descargas": ("Downloads", "Descargas"),
    "imagenes": ("Pictures", "Imágenes"),
    "videos": ("Videos",),
    "musica": ("Music", "Música"),
}
_PELIGROSOS = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".msi", ".scr", ".com", ".reg", ".py", ".lnk", ".hta", ".jar"}
_SI = re.compile(r"\b(si|confirmo|confirmado|adelante|hazlo|borralo|eliminalo|dale|procede)\b")

_pendiente = None  # (ruta, turno en que se pidió)
_turno = 0
_texto = ""


def _plano(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower().strip()


def nuevo_turno(texto):
    """cerebro.py la llama con cada frase del usuario (para confirmar borrados)."""
    global _turno, _texto
    _turno += 1
    _texto = _plano(texto)


def _ruta(texto):
    """Convierte 'descargas/fotos' o una ruta completa en una ruta segura."""
    partes = [p for p in re.split(r"[\\/]+", texto.strip()) if p]
    if partes and _plano(partes[0]) in _ALIAS:
        nombres = _ALIAS[_plano(partes[0])]
        bases = [b / n for b in (RAIZ, RAIZ / "OneDrive") for n in nombres]
        base = next((b for b in bases if b.is_dir()), RAIZ / nombres[0])
        ruta = base.joinpath(*partes[1:])
    else:
        ruta = Path(texto.strip()).expanduser()
        if not ruta.is_absolute():
            ruta = RAIZ / ruta
    ruta = ruta.resolve()
    if ruta != RAIZ and RAIZ not in ruta.parents:
        raise ValueError("solo puedo trabajar dentro de tu carpeta de usuario")
    if any(p.startswith(".") or p.lower() == "appdata" for p in ruta.relative_to(RAIZ).parts):
        raise ValueError("esa ubicación está protegida")
    return ruta


def listar_carpeta(ruta: str) -> str:
    carpeta = _ruta(ruta)
    if not carpeta.is_dir():
        return f"Error: no existe la carpeta {carpeta}."
    nombres = sorted(p.name + ("/" if p.is_dir() else "") for p in carpeta.iterdir() if not p.name.startswith("."))
    extra = f" (y {len(nombres) - 50} más)" if len(nombres) > 50 else ""
    return f"{carpeta}: " + (", ".join(nombres[:50]) or "vacía") + extra


def buscar_archivos(nombre: str, carpeta: str = "") -> str:
    base, buscado, hallados = _ruta(carpeta), _plano(nombre), []
    if not buscado:
        return "Error: falta el nombre a buscar."
    for raiz, carpetas, archivos in os.walk(base):
        carpetas[:] = [c for c in carpetas if not c.startswith(".") and c.lower() not in ("appdata", "node_modules", "__pycache__")]
        hallados += [os.path.join(raiz, n) for n in carpetas + archivos if buscado in _plano(n)]
        if len(hallados) >= 20:
            break
    return "\n".join(hallados[:20]) or f"No encontré nada llamado {nombre}."


def _acceso_de_confianza(destino):
    """Un acceso directo (.lnk) que está en el escritorio o el Menú Inicio, como los que abre abrir_app."""
    from acciones.apps import CARPETAS_ACCESOS

    if destino.suffix.lower() != ".lnk":
        return False
    return any(Path(c).resolve() in destino.parents for c in CARPETAS_ACCESOS if c)


def abrir_ruta(ruta: str) -> str:
    destino = _ruta(ruta)
    if not destino.exists():
        return f"Error: no existe {destino}."
    if destino.suffix.lower() in _PELIGROSOS and not _acceso_de_confianza(destino):
        return ("Error: por seguridad no ejecuto programas ni scripts desde aquí. "
                "Si es un programa o un acceso directo, usa abrir_app con su nombre.")
    os.startfile(destino)
    return f"Abriendo {destino.name}."


def leer_archivo(ruta: str) -> str:
    destino = _ruta(ruta)
    if not destino.is_file():
        return f"Error: no existe el archivo {destino}."
    with open(destino, encoding="utf-8", errors="replace") as f:
        texto = f.read(4000)
    if "\x00" in texto:
        return "Error: no es un archivo de texto."
    return texto or "El archivo está vacío."


def crear_carpeta(ruta: str) -> str:
    destino = _ruta(ruta)
    if destino.exists():
        return f"Ya existe {destino}."
    destino.mkdir(parents=True)
    return f"Carpeta creada: {destino}."


def crear_archivo(ruta: str, contenido: str = "") -> str:
    destino = _ruta(ruta)
    if destino.suffix.lower() in _PELIGROSOS:
        return "Error: por seguridad no creo programas ni scripts."
    if destino.exists():
        return f"Error: {destino.name} ya existe y no lo voy a sobrescribir."
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(contenido, encoding="utf-8")
    return f"Archivo creado: {destino}."


def _preparar(origen, destino):
    a, b = _ruta(origen), _ruta(destino)
    if not a.exists() or a == RAIZ:
        raise ValueError(f"no puedo usar {a}")
    if b.is_dir():
        b = b / a.name
    if b.exists():
        raise ValueError(f"ya existe {b}")
    if b.suffix.lower() in _PELIGROSOS and a.suffix.lower() != b.suffix.lower():
        raise ValueError("no convierto archivos en programas")
    return a, b


# Carpetas que los programas buscan en su sitio: moverlas puede romperlos
_NO_MOVER = {"jarvis", "capri", "rainmeter", "wallpaper engine", "my music", "my pictures", "my videos"}


def mover(origen: str, destino: str) -> str:
    a, b = _preparar(origen, destino)
    pedido = re.split(r"[\\/]+", origen.strip().rstrip("\\/"))[-1]
    if a.is_dir() and (_plano(a.name) in _NO_MOVER or _plano(pedido) in _NO_MOVER
                       or a.parent in (RAIZ, RAIZ / "OneDrive")):
        return f"Error: no muevo {pedido}; es una carpeta del sistema o de un programa."
    try:
        # rename mueve todo o nada. shutil.move copia y borra, y puede dejarlo a medias
        os.rename(a, b)
    except OSError as e:
        return (f"Error: no pude mover {a.name} y no cambié nada. "
                f"Puede estar abierto en un programa o protegido ({e.strerror}).")
    return f"Movido a {b}."


def copiar(origen: str, destino: str) -> str:
    a, b = _preparar(origen, destino)
    (shutil.copytree if a.is_dir() else shutil.copy2)(a, b)
    return f"Copiado en {b}."


def confirmado(clave):
    """True solo si ya se pidió esto en la frase anterior y ahora el usuario dice que sí."""
    global _pendiente
    if (_pendiente == (clave, _turno - 1) and _SI.search(_texto)
            and not re.search(r"\bno\b", _texto)):
        _pendiente = None
        return True
    _pendiente = (clave, _turno)
    return False


def editar_archivo(ruta: str, texto_nuevo: str, texto_viejo: str = "") -> str:
    """Reemplaza un fragmento, o añade al final si no se indica cuál. Guarda copia."""
    destino = _ruta(ruta)
    if not destino.is_file():
        return f"Error: no existe el archivo {destino}."
    if destino.suffix.lower() in _PELIGROSOS:
        return "Error: por seguridad no edito programas ni scripts."
    try:
        with open(destino, encoding="utf-8", newline="") as f:
            contenido = f.read()
    except UnicodeDecodeError:
        return "Error: no es un archivo de texto que pueda editar."
    if "\x00" in contenido:
        return "Error: no es un archivo de texto."
    salto = "\r\n" if "\r\n" in contenido else "\n"
    nuevo, viejo = (t.replace("\r\n", "\n").replace("\n", salto) for t in (texto_nuevo, texto_viejo))
    if viejo:
        veces = contenido.count(viejo)
        if veces != 1:
            return f"Error: ese fragmento aparece {veces} veces; necesito uno que aparezca una sola vez."
        resultado = contenido.replace(viejo, nuevo)
    else:
        union = "" if not contenido or contenido.endswith("\n") else salto
        resultado = contenido + union + nuevo
    copia = destino.with_name(f"{destino.name}.{time.time_ns()}.bak")
    shutil.copy2(destino, copia)
    with open(destino, "w", encoding="utf-8", newline="") as f:
        f.write(resultado)
    return f"Archivo editado. Copia del original: {copia.name}."


def eliminar(ruta: str) -> str:
    """Manda a la papelera, solo tras un 'sí' del usuario en una frase posterior."""
    destino = _ruta(ruta)
    if not destino.exists() or destino == RAIZ or destino.parent == RAIZ:
        return f"Error: no puedo eliminar {destino}."
    if not confirmado(("eliminar", destino)):
        return f"NO eliminado todavía. Pregunta al usuario si confirma enviar {destino} a la papelera."
    from send2trash import send2trash

    send2trash(str(destino))
    return f"{destino.name} enviado a la papelera."