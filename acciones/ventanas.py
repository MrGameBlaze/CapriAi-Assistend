"""Cierra programas y juegos abiertos, como pulsar la X de su ventana."""
import os
import subprocess
import time
import unicodedata

from acciones.archivos import confirmado

WM_CLOSE = 0x0010
# Nunca se cierran: partes de Windows y los programas desde los que corre Capri
PROTEGIDOS = {
    "explorer.exe", "csrss.exe", "winlogon.exe", "dwm.exe", "svchost.exe", "system", "taskmgr.exe",
    "python.exe", "pythonw.exe", "py.exe", "cmd.exe", "powershell.exe", "pwsh.exe",
    "windowsterminal.exe", "wt.exe", "conhost.exe", "openconsole.exe",
}
_TITULOS_PROTEGIDOS = {"program manager"}


def _plano(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower().strip()


def elegir(ventanas, nombre, propio_pid):
    """De [(hwnd, título, pid, exe)] devuelve (las que hay que cerrar, las protegidas que coinciden)."""
    buscado = _plano(nombre)
    buscado = buscado[:-4] if buscado.endswith(".exe") else buscado
    if not buscado:
        return [], []
    elegidas, protegidas = [], []
    for v in ventanas:
        _, titulo, pid, exe = v
        sin_ext = _plano(exe)[:-4] if _plano(exe).endswith(".exe") else _plano(exe)
        if buscado not in _plano(titulo) and buscado not in sin_ext:
            continue
        if pid == propio_pid or _plano(exe) in PROTEGIDOS or _plano(titulo) in _TITULOS_PROTEGIDOS:
            protegidas.append(v)
        else:
            elegidas.append(v)
    return elegidas, protegidas


def _api():
    import ctypes
    from ctypes import wintypes

    return ctypes, wintypes, ctypes.windll.user32, ctypes.windll.kernel32


def _nombre_proceso(pid, kernel32, ctypes, wintypes):
    kernel32.OpenProcess.restype = wintypes.HANDLE
    manejador = kernel32.OpenProcess(0x1000, False, pid)  # consultar información limitada
    if not manejador:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        tam = wintypes.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(manejador, 0, buf, ctypes.byref(tam)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        kernel32.CloseHandle(manejador)


def _ventanas():
    """[(hwnd, título, pid, exe)] de las ventanas visibles con título."""
    ctypes, wintypes, user32, kernel32 = _api()
    encontradas = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def revisar(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            largo = user32.GetWindowTextLengthW(hwnd)
            if largo:
                buf = ctypes.create_unicode_buffer(largo + 1)
                user32.GetWindowTextW(hwnd, buf, largo + 1)
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                encontradas.append((hwnd, buf.value, pid.value,
                                    _nombre_proceso(pid.value, kernel32, ctypes, wintypes)))
        return True

    user32.EnumWindows(revisar, 0)
    return encontradas


def cerrar_app(nombre: str, forzar: bool = False) -> str:
    """Cierra un programa o juego abierto por el nombre de su ventana o de su proceso."""
    if os.name != "nt":
        return "Error: cerrar aplicaciones solo funciona en Windows."
    elegidas, protegidas = elegir(_ventanas(), nombre, os.getpid())
    if not elegidas:
        if protegidas:
            return f"Error: {nombre} es parte del sistema o de este programa y no lo cierro."
        return f"No veo ninguna ventana abierta de {nombre}."
    if forzar:
        if not confirmado(("cerrar_forzado", _plano(nombre))):
            return (f"Sin cerrar todavía. Pregunta al usuario si confirma forzar el cierre de {nombre}: "
                    "se pierde lo que no esté guardado.")
        for pid in sorted({v[2] for v in elegidas}):
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True,
                           creationflags=0x08000000)  # sin abrir una ventana de consola
        return f"Cierre forzado de {nombre}."
    _, _, user32, _ = _api()
    for hwnd, *_ in elegidas:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    time.sleep(2.5)
    siguen = [v for v in elegidas if user32.IsWindow(v[0]) and user32.IsWindowVisible(v[0])]
    if siguen:
        return (f"Pedí cerrar {nombre} pero sigue abierto: puede estar guardando o pidiendo "
                "confirmación. Si el usuario quiere, se puede forzar el cierre.")
    return f"Cerré {nombre}."
