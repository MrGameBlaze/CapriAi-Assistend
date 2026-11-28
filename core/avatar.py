"""Avatar animado y globo de diálogo. Vive en su propio hilo; los demás solo cambian variables.

Capri tiene vida propia: pasea por la parte baja de la pantalla, se sube a los bordes de las
ventanas, se sienta, se acuesta, duerme, baila... y se aparta si el ratón se queda sobre ella.
"""
import ctypes
import gc
import glob
import logging
import math
import os
import random
import threading
import time
import tkinter as tk
from collections import OrderedDict, deque, namedtuple
from contextlib import contextmanager

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

from ajustes import A

try:  # para que las coordenadas coincidan con las de la pantalla real
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except (AttributeError, OSError):
    pass

CARPETA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITES = os.path.join(CARPETA, "sprites")
INTROS = os.path.join(CARPETA, "intros")
FUENTES = os.path.join(CARPETA, "fonts")
ALTO = A.avatar_alto   # altura del personaje en píxeles (CAPRI_AVATAR_ALTO)
CON_INTRO = A.avatar_intro  # animación a pantalla completa al arrancar
CLAVE = "#010203"   # color que Windows vuelve transparente
MARGEN = 14         # espacio para los saltitos al hablar
ESC = ALTO / 384    # todos los sprites usan la misma escala (las tiras de 384 px de alto)

# --- Comportamiento: retoca estos valores si algo no queda bien -----------------------------
VIDA = bool(getattr(A, "avatar_vida", True))  # False = se queda quieta como antes
C_PIE = 0.945        # en qué fracción de la altura del cuadro están los pies
C_POSADA = 0.64      # fracción donde queda "el asiento" al sentarse en el borde de una ventana
C_ACOSTADA = 0.55    # idem al estar acostada sobre el borde
C_COLGADA = 0.90
CAMINA_DERECHA = True    # si al ir a la derecha camina "de espaldas", ponlo en False
VELOCIDAD = ALTO * 0.55  # píxeles por segundo al caminar
GRAVEDAD = ALTO * 9      # al soltarla en el aire, cae hasta una ventana o el suelo
T_ACOSTARSE = 60         # segundos sin actividad, sentada, antes de acostarse
T_DORMIR = 120           # segundos sin actividad, acostada, antes de dormirse
T_DORMIR_PIE = 180       # segundos sin actividad, de pie, antes de dormir o buscar ventana
HUIR_DEL_RATON = True    # se aparta si el ratón se queda 3 s encima de ella
EFECTO_PENSAR = True     # aura (form.png) cada vez que empieza a pensar
LANZAR_MAX = ALTO * 16   # velocidad máxima (px/s) al lanzarla con el ratón
ROCE_AIRE = 0.6          # cuánto frena el aire el vuelo horizontal (por segundo)
CHOQUE_DURO = ALTO * 6   # velocidad de caída a partir de la cual aterriza con un glitch

Tira = namedtuple("Tira", "archivo ancho fps contacto bucle esc")


def _t(archivo, ancho, fps, contacto, bucle=False, esc=None):
    return Tira(archivo, ancho, fps, contacto, bucle, esc)


# clave: (archivo sin .png, ancho de cada cuadro en el original, cuadros por segundo, ...)
_TIRAS = {
    # --- de pie ---
    "reposo": _t("idle", 116, 20, C_PIE, True),
    "parpadeo": _t("idle_blink", 116, 16, C_PIE),
    "parpadeo_glitch": _t("idle_blink_glitch", 116, 16, C_PIE),
    "boca": _t("idle_mouth", 116, 12, C_PIE, True),
    "hablando": _t("idle_mouth", 116, 12, C_PIE, True),      # reposo + boca
    "pensando": _t("glitch", 240, 12, C_PIE, True),
    "arrastre": _t("dangle", 240, 15, C_COLGADA, True),
    "llegada": _t("arrive", 240, 16, C_PIE),
    "salida": _t("leave", 240, 16, C_PIE),
    "caminar": _t("walk", 240, 14, C_PIE, True),
    "caminar_hablando": _t("walk", 240, 14, C_PIE, True),    # caminar + mouth
    "bailar": _t("dance", 240, 12, C_PIE),
    "sonrisa": _t("grin", 240, 12, C_PIE),
    "parada": _t("blink", 240, 8, C_PIE),
    "parada_glitch": _t("blink_glitch", 240, 8, C_PIE),
    "dormir": _t("sleep", 240, 8, C_PIE, True),
    "despertar": _t("wake", 240, 14, C_PIE),
    # --- sentada en el borde de una ventana ---
    "posada": _t("perch", 196, 20, C_POSADA, True),
    "posada_hablar": _t("perch_talk", 196, 20, C_POSADA, True),
    "posada_musica": _t("perch_music", 196, 20, C_POSADA, True),
    "posada_parpadeo": _t("perch_blink", 196, 16, C_POSADA),
    "posada_parpadeo_glitch": _t("perch_blink_glitch", 196, 16, C_POSADA),
    "posada_glitch": _t("perch_glitch", 288, 12, C_POSADA),
    "posada_llegada": _t("perch_arrive", 288, 16, C_POSADA),
    "posada_salida": _t("perch_leave", 288, 16, C_POSADA),
    # --- acostada sobre el borde ---
    "acostada": _t("laydown", 372, 20, C_ACOSTADA, True),
    "acostada_hablar": _t("laydown_talk", 372, 20, C_ACOSTADA, True),
    "acostada_sueno": _t("laydown_sleep", 372, 12, C_ACOSTADA, True),
    "acostada_parpadeo": _t("laydown_blink", 372, 16, C_ACOSTADA),
    "acostada_parpadeo_glitch": _t("laydown_blink_glitch", 372, 16, C_ACOSTADA),
    "acostada_glitch": _t("laydown_glitch", 440, 12, C_ACOSTADA),
    "acostada_salida": _t("laydown_leave", 440, 16, C_ACOSTADA),
    # --- efectos (ventanas aparte) y capas ---
    "mouth": _t("mouth", 240, 14, C_PIE, True),
    "clic": _t("click", 144, 20, 0.5, False, 1.0),
    "forma": _t("form", 576, 16, 0.5),
}
_EFECTOS = ("boca", "mouth", "clic", "forma")

_hablando = threading.Event()
_salir = threading.Event()
_visible = threading.Event()
_visible.set()
_destino = None      # x donde debe ponerse (ir_junto_a)
_estado = "reposo"
_globo = ("", 0.0)  # (texto, hora a la que se oculta; 0 = visible mientras habla)
_hilo = None
_imagen_fija = None  # ruta de una imagen fija; None = animaciones de sprites/ e intros/
_efectos = deque()   # (clave, x, y) pendientes de mostrarse
_musica = threading.Event()  # suena música: sentada la mece, de pie baila


# ---------------------------------------------------------------------------------------------
# Carga de sprites
# ---------------------------------------------------------------------------------------------
def _recortar(imagen):
    """La transparencia de Tk es todo o nada."""
    fondo = Image.new("RGB", imagen.size, CLAVE)
    fondo.paste(imagen, mask=imagen.getchannel("A").point(lambda a: 255 if a > 128 else 0))
    return fondo


_INFO = {}


def _info(clave):
    """(número de cuadros, ancho y alto ya escalados). Solo lee la cabecera del PNG."""
    if clave in _INFO:
        return _INFO[clave]
    t = _TIRAS[clave]
    esc = t.esc or ESC
    try:
        with Image.open(os.path.join(SPRITES, t.archivo + ".png")) as im:
            w0, h0 = im.size
        r = (w0 // t.ancho, round(t.ancho * esc), round(h0 * esc))
    except OSError:
        r = (0, round(t.ancho * esc), round(384 * esc))
    _INFO[clave] = r
    return r


def _hay_sprites():
    return not _imagen_fija and _info("reposo")[0] > 0


def _n(clave):
    """Cuántos cuadros tiene una animación (1 si no hay sprites: figura provisional)."""
    if clave == "nada":
        return 1
    return _info(clave)[0] if _hay_sprites() else 1


def _provisional(color):
    im = Image.new("RGBA", (140, 140))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 136, 136), fill=(10, 30, 50, 255), outline=color, width=6)
    d.ellipse((45, 45, 95, 95), fill=color)
    return im


def _cargar_fija(ruta):
    """Una sola imagen (por ejemplo avatar.png) para todos los estados: sin sprites ni intros."""
    if not os.path.isabs(ruta):
        ruta = os.path.join(CARPETA, ruta)
    try:
        im = Image.open(ruta).convert("RGBA")
    except OSError:
        logging.warning("No pude abrir la imagen del avatar: %s", ruta)
        return _provisional((0, 200, 255, 255))
    return im.resize((round(im.width * ALTO / im.height), ALTO), Image.LANCZOS)


_fija_cache = {}


def _sustituto(clave):
    """Un solo cuadro cuando no hay sprites (imagen fija o círculos de colores)."""
    if _imagen_fija:
        if "fija" not in _fija_cache:
            _fija_cache["fija"] = _cargar_fija(_imagen_fija)
        return [_fija_cache["fija"]]
    if clave in ("pensando", "posada_glitch", "acostada_glitch"):
        return [_provisional((255, 185, 40, 255))]
    if clave.startswith(("posada", "acostada")):
        return [_provisional((60, 230, 110, 255))]
    return [_provisional((0, 200, 255, 255))]


def _leer(archivo, ancho, esc):
    tira = Image.open(os.path.join(SPRITES, archivo + ".png")).convert("RGBA")
    w, h = max(1, round(ancho * esc)), max(1, round(tira.height * esc))
    return [tira.crop((x, 0, x + ancho, tira.height)).resize((w, h), Image.LANCZOS)
            for x in range(0, tira.width - ancho + 1, ancho)]


def _decodificar(clave, lado):
    """Lista de imágenes PIL de una animación. lado=1: mirando al otro lado."""
    t = _TIRAS[clave]
    try:
        espejar = bool(lado)
        if clave == "hablando":  # la boca va encima del cuerpo en reposo
            base, capa = _leer("idle", 116, ESC), _leer("idle_mouth", 116, ESC)
            cuadros = [Image.alpha_composite(base[i % len(base)], b) for i, b in enumerate(capa)]
        elif clave == "caminar_hablando":
            base, capa = _leer("walk", 240, ESC), _leer("mouth", 240, ESC)
            cuadros = [Image.alpha_composite(b, capa[i % len(capa)]) for i, b in enumerate(base)]
        else:
            archivo = t.archivo
            if lado and os.path.exists(os.path.join(SPRITES, archivo + "_flipped.png")):
                archivo += "_flipped"   # el sprite ya viene dibujado al revés
                espejar = False
            cuadros = _leer(archivo, t.ancho, t.esc or ESC)
        if espejar:
            cuadros = [ImageOps.mirror(c) for c in cuadros]
        return cuadros or _sustituto(clave)
    except OSError:
        logging.warning("No pude cargar el sprite %s", t.archivo)
        return _sustituto(clave)


_listos = OrderedDict()  # (clave, lado) -> cuadros ya decodificados por la hebra de precarga
_pidiendo = set()


def _cuadros(clave, lado):
    if not _hay_sprites():
        return _sustituto(clave)
    previo = _listos.pop((clave, lado), None)
    return previo if previo else _decodificar(clave, lado)


def _precargar(clave, lado):
    """Decodifica en segundo plano una animación que se va a necesitar enseguida."""
    k = (clave, lado)
    if clave == "nada" or not _hay_sprites() or k in _listos or k in _pidiendo:
        return
    _pidiendo.add(k)

    def trabajo():
        try:
            _listos[k] = _decodificar(clave, lado)
            while len(_listos) > 10:
                try:
                    _listos.popitem(last=False)
                except KeyError:
                    break
        finally:
            _pidiendo.discard(k)

    threading.Thread(target=trabajo, daemon=True).start()


class _Fotos:
    """Caché de PhotoImage con límite, para no llenar la memoria con ~1000 cuadros."""
    MAX = 16

    def __init__(self, raiz):
        self.raiz = raiz
        self.cache = OrderedDict()

    def get(self, clave, lado, en_uso=()):
        k = (clave, lado)
        if k in self.cache:
            self.cache.move_to_end(k)
            return self.cache[k]
        fotos = [ImageTk.PhotoImage(_recortar(i), master=self.raiz) for i in _cuadros(clave, lado)]
        self.cache[k] = fotos
        for viejo in list(self.cache):
            if len(self.cache) <= self.MAX:
                break
            if viejo != k and viejo not in en_uso:
                del self.cache[viejo]
        return fotos


# ---------------------------------------------------------------------------------------------
# Windows: ventanas, ratón, pantalla
# ---------------------------------------------------------------------------------------------
_u32 = _dwm = _CB = wintypes = None
if os.name == "nt":
    try:
        from ctypes import wintypes
        _u32, _dwm = ctypes.windll.user32, ctypes.windll.dwmapi
        _CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        _u32.WindowFromPoint.argtypes = [wintypes.POINT]
        _u32.WindowFromPoint.restype = wintypes.HWND
        _u32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        _u32.GetAncestor.restype = wintypes.HWND
        _u32.GetForegroundWindow.restype = wintypes.HWND
        for _f in (_u32.IsWindowVisible, _u32.IsIconic, _u32.IsWindow, _u32.GetWindowTextLengthW):
            _f.argtypes = [wintypes.HWND]
        _u32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        _u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
        _u32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        _u32.EnumWindows.argtypes = [_CB, wintypes.LPARAM]
        _u32.GetCursorPos.argtypes = [ctypes.c_void_p]
        _u32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                                               wintypes.UINT]
        _dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p,
                                               wintypes.DWORD]
    except (AttributeError, OSError):
        _u32 = _dwm = None

_CLASES_IGNORADAS = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                     "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow"}


def _rect_de(h):
    r = wintypes.RECT()
    if _dwm.DwmGetWindowAttribute(h, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        if not _u32.GetWindowRect(h, ctypes.byref(r)):
            return None
    return (r.left, r.top, r.right, r.bottom)


def _clase_de(h):
    buf = ctypes.create_unicode_buffer(64)
    _u32.GetClassNameW(h, buf, 64)
    return buf.value


def _util(h):
    """Visible, no minimizada y no oculta en otro escritorio virtual."""
    if not (_u32.IsWindow(h) and _u32.IsWindowVisible(h)) or _u32.IsIconic(h):
        return False
    oculta = ctypes.c_int(0)
    _dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(oculta), 4)
    return not oculta.value


class _Entorno:
    """Lo que Capri necesita saber del escritorio. Sin Windows devuelve valores neutros."""

    def __init__(self, raiz):
        self.raiz = raiz
        self.propias = [raiz]
        self._pant = (0.0, None)
        self._vent = (0.0, [])
        self._juego = (0.0, False)
        self._cub = {}

    # --- sprites (para la lógica de Vida)
    def tiene(self, clave):
        return clave == "nada" or _n(clave) > 0

    def nframes(self, clave):
        return _n(clave)

    def precargar(self, clave, lado):
        _precargar(clave, lado)

    # --- escritorio
    def _hwnd(self, w):
        try:
            return _u32.GetAncestor(w.winfo_id(), 2)
        except tk.TclError:
            return None

    def _propios(self):
        return {h for h in (self._hwnd(w) for w in self.propias) if h}

    def pantalla(self):
        """Área de trabajo (sin la barra de tareas): izquierda, arriba, derecha, abajo."""
        ahora = time.time()
        if self._pant[1] is None or ahora - self._pant[0] > 2:
            medida = None
            if _u32:
                r = wintypes.RECT()
                if _u32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0):
                    medida = (r.left, r.top, r.right, r.bottom)
            if medida is None:
                medida = (0, 0, self.raiz.winfo_screenwidth(), self.raiz.winfo_screenheight() - 40)
            self._pant = (ahora, medida)
        return self._pant[1]

    def cursor(self):
        if _u32:
            p = wintypes.POINT()
            if _u32.GetCursorPos(ctypes.byref(p)):
                return p.x, p.y
        return self.raiz.winfo_pointerxy()

    def ventanas(self):
        """Ventanas de verdad (con título, visibles, de tamaño razonable): [(id, l, t, r, b)]."""
        ahora = time.time()
        if ahora - self._vent[0] < 0.5:
            return self._vent[1]
        res = []
        if _u32:
            propios = self._propios()

            def revisar(h, _):
                try:
                    if h in propios or not _util(h) or not _u32.GetWindowTextLengthW(h):
                        return True
                    if _u32.GetWindowLongW(h, -20) & 0x08000080:  # toolwindow / noactivate
                        return True
                    if _clase_de(h) in _CLASES_IGNORADAS:
                        return True
                    r = _rect_de(h)
                    if r and r[2] - r[0] >= 200 and r[3] - r[1] >= 100:
                        res.append((h,) + r)
                except OSError:
                    pass
                return True

            try:
                _u32.EnumWindows(_CB(revisar), 0)
            except OSError:
                pass
        self._vent = (ahora, res)
        return res

    def visible(self, h, x, t):
        """¿Se ve el borde superior de la ventana h en x? (que no la tape otra ventana)."""
        if not _u32:
            return False
        try:
            p = _u32.WindowFromPoint(wintypes.POINT(int(x), int(t) + 8))
            if not p:
                return False
            raiz = _u32.GetAncestor(p, 2)
            return raiz == h or raiz in self._propios()
        except OSError:
            return False

    def rect(self, h, x):
        """Posición actual de la ventana, o None si se cerró, minimizó o la tapó otra."""
        if not _u32 or not _util(h):
            return None
        r = _rect_de(h)
        if not r:
            return None
        ahora = time.time()
        ultima, tapada = self._cub.get(h, (0.0, 0))
        if ahora - ultima > 0.4:
            ok = self.visible(h, min(max(x, r[0] + 10), r[2] - 10), r[1])
            tapada = 0 if ok else tapada + 1
            self._cub[h] = (ahora, tapada)
        return None if tapada >= 3 else r

    def juego(self):
        """¿Hay una aplicación a pantalla completa (un juego) delante?"""
        ahora = time.time()
        if ahora - self._juego[0] < 0.5 or not _u32:
            return self._juego[1]
        res = False
        try:
            h = _u32.GetForegroundWindow()
            if h and h not in self._propios() and _clase_de(h) not in _CLASES_IGNORADAS:
                r = _rect_de(h)
                res = bool(r) and (r[0] <= 0 and r[1] <= 0
                                   and r[2] >= _u32.GetSystemMetrics(0)
                                   and r[3] >= _u32.GetSystemMetrics(1))
        except OSError:
            pass
        self._juego = (ahora, res)
        return res


# ---------------------------------------------------------------------------------------------
# La "vida" de Capri: decide qué hace sin depender de Tk (se puede probar sola)
# ---------------------------------------------------------------------------------------------
class _Clip:
    __slots__ = ("clave", "t0", "lado", "base", "dur")

    def __init__(self, clave, t0, lado, base, dur):
        self.clave, self.t0, self.lado, self.base, self.dur = clave, t0, lado, base, dur


class Vida:
    """modo: 'pie' (en el suelo), 'posada' (sentada en una ventana) o 'acostada' (en una ventana).
    pos = punto de contacto con el suelo o con el borde de la ventana, en coordenadas de pantalla.
    Los clips 'base' se repiten y se sustituyen al instante; los demás se reproducen enteros."""

    def __init__(self, env, ahora, activa=True):
        self.env, self.activa = env, activa
        self.modo, self.sueno, self.lado = "pie", False, 0
        a = env.pantalla()
        self.pos = [a[2] - ALTO * 0.6, a[3]]       # esquina inferior derecha, como antes
        self.hwnd, self.ox = None, 0.0
        self.cola, self.clip = deque(), None
        self.destino_x = None
        self.actividad = ahora
        self.prox_micro = ahora + random.uniform(4, 8)
        self.prox_dec = ahora + random.uniform(8, 14)
        self.llegada_en_ventana, self.estancia = ahora, 200.0
        self.musica_hasta = 0.0
        self.arrastrando, self.caida = False, None
        self.muestras, self.vx, self.musica = deque(maxlen=8), 0.0, False
        self.saliendo = self.cerrando = self.fin = self.juego_ya = False
        self.raton_t = None
        self.t_ant = ahora
        self._poner("llegada", ahora) or self._poner("reposo", ahora, base=True)

    # --- clips ---------------------------------------------------------------------------
    def _poner(self, clave, ahora, base=False, dur=None):
        if clave != "nada" and not self.env.tiene(clave):
            if not base:
                return False
            clave = "reposo"
        self.clip = _Clip(clave, ahora, self.lado, base, dur)
        return True

    def _terminado(self, ahora):
        c = self.clip
        if c.dur is not None:
            return ahora - c.t0 >= c.dur
        if c.base:
            return False
        return (ahora - c.t0) * _TIRAS[c.clave].fps >= max(1, self.env.nframes(c.clave))

    def _avanzar(self, ahora):
        """Procesa la cola hasta poner un clip nuevo. True si lo logró."""
        while self.cola:
            it = self.cola.popleft()
            if isinstance(it, tuple):
                if it[0] == "ocultar":
                    self._poner("nada", ahora, dur=it[1])
                    return True
                self._accion(it, ahora)
            elif self._poner(it, ahora):
                return True
        return False

    def _accion(self, it, ahora):
        k = it[0]
        if k == "modo":
            self.modo = it[1]
            if it[1] == "pie":
                self.hwnd, self.saliendo = None, False
        elif k == "lado":
            self.lado = it[1]
        elif k == "sueno":
            self.sueno = it[1]
        elif k == "ir":
            self._caminar_a(it[1], ahora)
        elif k == "suelo":
            a = self.env.pantalla()
            x = self.pos[0] if it[1] is None else it[1]
            m = ALTO * 0.3
            self.pos = [min(max(x, a[0] + m), a[2] - m), a[3]]
            self.hwnd = None
        elif k == "mover":
            h, x = it[1], it[2]
            r = self.env.rect(h, x)
            if r is None:  # la ventana ya no está: baja al suelo
                self.cola.clear()
                self.cola.extend([("suelo", None), ("modo", "pie"), "llegada"])
            else:
                self.hwnd, self.ox, self.pos = h, x - r[0], [x, r[1]]
                self.saliendo = False
                self.llegada_en_ventana = ahora
                self.estancia = random.uniform(60, 150)
                self.musica_hasta = 0.0

    # --- movimiento ----------------------------------------------------------------------
    def mover(self, x, y, t=None):
        """El usuario la arrastra con el ratón (se guardan las últimas posiciones para lanzarla)."""
        self.pos = [x, y]
        self.muestras.append((time.time() if t is None else t, x, y))

    def _caminar_a(self, x, ahora):
        a = self.env.pantalla()
        m = ALTO * 0.3
        x = min(max(x, a[0] + m), a[2] - m)
        if self.modo != "pie" or abs(x - self.pos[0]) < ALTO * 0.15:
            return False
        self.destino_x, self.sueno = x, False
        self.lado = 0 if (x > self.pos[0]) == CAMINA_DERECHA else 1
        self._poner("caminar", ahora, base=True)
        return True

    def _caminar(self, dt, ahora):
        if self.destino_x is None or self.modo != "pie":
            return
        paso, dx = VELOCIDAD * dt, self.destino_x - self.pos[0]
        if abs(dx) <= paso:
            self.pos[0], self.destino_x = self.destino_x, None
            self.cola.append("parada")
        else:
            self.pos[0] += paso if dx > 0 else -paso

    def ir(self, x, ahora):
        """Pedido desde fuera: ponerse junto a un punto sin taparlo."""
        if self.cerrando:
            return
        if self.modo != "pie":
            self._plan_a_suelo(x)
        elif self.sueno:
            self.sueno = False
            self.cola.extend(["despertar", ("ir", x)])
        else:
            self._caminar_a(x, ahora)

    # --- ventanas ------------------------------------------------------------------------
    def _salida_clip(self):
        return {"pie": "salida", "posada": "posada_salida", "acostada": "acostada_salida"}[self.modo]

    def _buscar_ventana(self, a):
        """(ventana, x) donde sentarse: borde visible, con sitio encima y dentro de la pantalla."""
        sobre, cands = ALTO * C_POSADA, []
        for h, l, t, r, b in self.env.ventanas():
            if h == self.hwnd or r - l < ALTO * 1.3 or b - t < ALTO * 0.6:
                continue
            if t - sobre < a[1] + 4 or t > a[3] - ALTO * 0.6:
                continue
            lo, hi = max(l + ALTO * 0.4, a[0] + ALTO * 0.3), min(r - ALTO * 0.4, a[2] - ALTO * 0.3)
            if hi > lo:
                cands.append((h, lo, hi, t))
        random.shuffle(cands)
        for h, lo, hi, t in cands[:4]:
            x = random.uniform(lo, hi)
            if self.env.visible(h, x, t):
                return h, x
        return None

    def _plan_a_ventana(self, h, x):
        self.sueno, self.musica_hasta, self.saliendo = False, 0.0, True
        lado = random.randint(0, 1)
        self.cola.extend([self._salida_clip(), ("ocultar", 0.35), ("lado", lado), ("mover", h, x),
                          ("modo", "posada"), "posada_llegada"])
        for c in ("posada", "posada_llegada", "posada_parpadeo", "posada_hablar"):
            self.env.precargar(c, lado)

    def _plan_a_suelo(self, x=None):
        a = self.env.pantalla()
        if x is None:
            w = a[2] - a[0]
            x = random.choice([a[0] + 0.1 * w, a[2] - 0.1 * w]) + random.uniform(-60, 60)
        self.sueno, self.musica_hasta, self.saliendo = False, 0.0, True
        self.cola.extend([self._salida_clip(), ("ocultar", 0.3), ("suelo", x), ("modo", "pie"),
                          "llegada"])
        self.env.precargar("reposo", self.lado)

    def _seguir_ventana(self, ahora):
        if not self.hwnd or self.saliendo or self.modo == "pie":
            return
        r = self.env.rect(self.hwnd, self.pos[0])
        a = self.env.pantalla()
        if r is None or r[1] - ALTO * C_POSADA < a[1]:  # se cerró, la tapan o se maximizó
            self.cola.clear()
            self._plan_a_suelo(self.pos[0])
            return
        self.ox = min(max(self.ox, ALTO * 0.3), max(ALTO * 0.3, r[2] - r[0] - ALTO * 0.3))
        self.pos = [r[0] + self.ox, r[1]]

    # --- arrastre y caída ----------------------------------------------------------------
    def _empezar_arrastre(self, ahora):
        self.hwnd, self.saliendo, self.modo = None, False, "pie"
        self.cola.clear()
        self.sueno, self.destino_x, self.caida, self.musica_hasta = False, None, None, 0.0
        self.muestras.clear()
        self.vx = 0.0
        self._poner("arrastre", ahora, base=True)

    def _velocidad(self, ahora):
        """Velocidad del ratón justo antes de soltarla (px/s). Cero si la soltó quieta."""
        m = [p for p in self.muestras if self.muestras[-1][0] - p[0] <= 0.1]
        if len(m) < 2 or ahora - m[-1][0] > 0.15 or m[-1][0] - m[0][0] < 0.02:
            return 0.0, 0.0
        dt = m[-1][0] - m[0][0]
        vx, vy = (m[-1][1] - m[0][1]) / dt, (m[-1][2] - m[0][2]) / dt
        fuerza = math.hypot(vx, vy)
        if fuerza > LANZAR_MAX:
            vx, vy = vx * LANZAR_MAX / fuerza, vy * LANZAR_MAX / fuerza
        return vx, vy

    def _soltar(self, ahora):
        """Soltada en el aire o lanzada hacia arriba: vuela y cae; en el suelo, se queda."""
        vx, vy = self._velocidad(ahora)
        suelo = self.env.pantalla()[3]
        if self.pos[1] < suelo - 8 or vy < -ALTO * 2:
            self.vx, self.caida = vx, vy
        else:
            self.pos[1] = suelo
            self.cola.append("parada")

    def _caer(self, ahora, dt):
        a = self.env.pantalla()
        m = ALTO * 0.3
        vy = self.caida + GRAVEDAD * dt
        self.vx *= max(0.0, 1 - ROCE_AIRE * dt)
        nx, ny = self.pos[0] + self.vx * dt, self.pos[1] + vy * dt
        if nx < a[0] + m:                       # rebota en los lados con menos fuerza
            nx, self.vx = a[0] + m, abs(self.vx) * 0.5
        elif nx > a[2] - m:
            nx, self.vx = a[2] - m, -abs(self.vx) * 0.5
        techo = a[1] + ALTO * C_PIE
        if ny < techo:
            ny, vy = techo, abs(vy) * 0.4
        for h, l, t, r, b in self.env.ventanas():
            if (vy > 0 and l + 12 <= nx <= r - 12 and self.pos[1] <= t <= ny
                    and t - ALTO * C_POSADA >= a[1] and self.env.visible(h, nx, t)):
                self.hwnd, self.ox, self.pos = h, nx - l, [nx, t]
                self.modo, self.caida, self.vx = "posada", None, 0.0
                self.lado = random.randint(0, 1)
                self.llegada_en_ventana, self.estancia = ahora, random.uniform(60, 150)
                self._poner("posada", ahora, base=True)
                return
        if ny >= a[3]:
            self.pos = [nx, a[3]]
            self.caida, self.vx = None, 0.0
            self.cola.append("parada_glitch" if vy > CHOQUE_DURO else "parada")
            return
        self.pos, self.caida = [nx, ny], vy

    # --- decisiones ----------------------------------------------------------------------
    def _x_paseo(self, a):
        w = a[2] - a[0]
        if random.random() < 0.7:   # prefiere los extremos para no estorbar
            zona = random.choice([(a[0] + 0.04 * w, a[0] + 0.22 * w), (a[2] - 0.22 * w, a[2] - 0.04 * w)])
            x = random.uniform(*zona)
        else:
            x = self.pos[0] + random.choice([-1, 1]) * random.uniform(120, 320)
        return x

    def _decidir(self, ahora):
        a, inact, r = self.env.pantalla(), ahora - self.actividad, random.random()
        self.prox_dec = ahora + random.uniform(8, 20)
        m = self.modo
        if m == "pie":
            if self.sueno:
                return
            v = self._buscar_ventana(a)
            if inact > T_DORMIR_PIE:
                if v and r < 0.7:
                    self._plan_a_ventana(*v)
                else:
                    self.sueno = True
            elif r < 0.45:
                self._caminar_a(self._x_paseo(a), ahora)
            elif r < 0.70:
                if v:
                    self._plan_a_ventana(*v)
                else:
                    self._caminar_a(self._x_paseo(a), ahora)
            elif r < 0.78:
                self.cola.extend(["bailar", "bailar", "sonrisa"])
            elif r < 0.90:
                self.cola.append("sonrisa")
            elif r < 0.95:
                self.lado = 1 - self.lado   # se gira hacia el otro lado
            return
        if ahora - self.llegada_en_ventana > self.estancia:  # ya llevaba mucho rato aquí
            v = self._buscar_ventana(a)
            if v and r < 0.4:
                self._plan_a_ventana(*v)
            else:
                self._plan_a_suelo()
        elif m == "posada":
            if inact > T_ACOSTARSE and r < 0.7:
                self.cola.extend(["posada_glitch", ("modo", "acostada")])
            elif r < 0.35 and self.musica_hasta < ahora:
                self.musica_hasta = ahora + random.uniform(8, 16)
        elif m == "acostada" and inact > T_DORMIR and not self.sueno:
            self.sueno = True

    def _micro(self, ahora):
        """Parpadeos y pequeños glitches de vez en cuando."""
        if ahora < self.prox_micro:
            return
        self.prox_micro = ahora + random.uniform(3, 8)
        tabla = {"reposo": ("parpadeo", "parpadeo_glitch"),
                 "posada": ("posada_parpadeo", "posada_parpadeo_glitch"),
                 "posada_musica": ("posada_parpadeo", "posada_parpadeo_glitch"),
                 "acostada": ("acostada_parpadeo", "acostada_parpadeo_glitch")}
        if self.clip.clave in tabla:
            self.cola.append(tabla[self.clip.clave][1 if random.random() < 0.15 else 0])

    def _vigilar_raton(self, ahora, activo):
        """Si el ratón se queda encima de ella sin hacer nada, se aparta."""
        if not HUIR_DEL_RATON or self.modo != "pie" or activo or self.destino_x is not None:
            self.raton_t = None
            return
        cx, cy = self.env.cursor()
        if not (abs(cx - self.pos[0]) < ALTO * 0.3 and self.pos[1] - ALTO <= cy <= self.pos[1] + 4):
            self.raton_t = None
        elif self.raton_t is None:
            self.raton_t = ahora
        elif ahora - self.raton_t > 3:
            self.raton_t = None
            a = self.env.pantalla()
            x = a[0] + 0.12 * (a[2] - a[0]) if self.pos[0] > (a[0] + a[2]) / 2 else a[2] - 0.12 * (a[2] - a[0])
            if self.sueno:
                self.sueno = False
                self.cola.extend(["despertar", ("ir", x)])
            else:
                self._caminar_a(x, ahora)

    def _deseado(self, ahora, hablando, estado):
        m = self.modo
        if m == "pie":
            if self.destino_x is not None:
                return "caminar_hablando" if hablando else "caminar"
            if hablando:
                return "hablando"
            if estado == "pensando":
                return "pensando"
            if self.musica and not self.sueno:
                return "bailar"   # con música de verdad, baila en bucle
            return "dormir" if self.sueno else "reposo"
        if m == "posada":
            if hablando:
                return "posada_hablar"
            if estado == "pensando":
                return "posada_glitch"
            return "posada_musica" if (self.musica or self.musica_hasta > ahora) else "posada"
        if hablando:
            return "acostada_hablar"
        if estado == "pensando":
            return "acostada_glitch"
        return "acostada_sueno" if self.sueno else "acostada"

    def _base(self, ahora, hablando, estado):
        d = self._deseado(ahora, hablando, estado)
        c = self.clip
        if not (c.base and c.clave == d and c.lado == self.lado):
            self._poner(d, ahora, base=True)
            self.env.precargar(d, self.lado)

    # --- cierre --------------------------------------------------------------------------
    def cerrar(self, ahora):
        if self.cerrando:
            return
        self.cerrando = True
        self.cola.clear()
        self.destino_x = self.caida = None
        if not self._poner(self._salida_clip(), ahora):
            self.fin = True

    # --- un paso de reloj ----------------------------------------------------------------
    def paso(self, ahora, hablando, estado, arrastrando, juego=False, musica=False):
        self.musica = musica
        dt = max(0.0, min(ahora - self.t_ant, 0.2))
        self.t_ant = ahora
        activo = hablando or estado != "reposo"
        if activo or arrastrando:
            self.actividad = ahora
        if self.cerrando:
            if not self.fin and self._terminado(ahora):
                self.fin = True
            return
        if arrastrando:
            if not self.arrastrando:
                self._empezar_arrastre(ahora)
            self.arrastrando = True
            return
        if self.arrastrando:
            self.arrastrando = False
            self._soltar(ahora)
        if self.caida is not None:
            self._caer(ahora, dt)
            return
        self._seguir_ventana(ahora)
        self._caminar(dt, ahora)
        if not self.clip.base and not self._terminado(ahora):
            return   # una animación de una sola vez sigue en marcha
        if self.cola and self._avanzar(ahora):
            return
        if self.activa:
            if self.sueno and activo:
                self.sueno = False
                if self.modo == "pie":
                    self.cola.append("despertar")
            if juego and not self.juego_ya and self.modo == "pie" and not self.sueno:
                self.juego_ya = True   # con un juego a pantalla completa se hace a un lado
                self._caminar_a(self.env.pantalla()[2] - ALTO * 0.45, ahora)
            elif not juego:
                self.juego_ya = False
            self._vigilar_raton(ahora, activo)
            if (self.clip.base and not self.cola and not activo and not juego
                    and self.destino_x is None and ahora >= self.prox_dec):
                self._decidir(ahora)
            if self.clip.base and not self.cola and not activo:
                self._micro(ahora)
            if self.cola and self._avanzar(ahora):
                return
        self._base(ahora, hablando, estado)


# ---------------------------------------------------------------------------------------------
# Ventanas de Tk
# ---------------------------------------------------------------------------------------------
def _fuente():
    """Primera fuente de la carpeta fonts, o la de Windows."""
    archivos = sorted(glob.glob(os.path.join(FUENTES, "*.[ot]tf")))
    elegida = A.fuente
    archivos.sort(key=lambda a: elegida.lower() not in os.path.basename(a).lower())
    for archivo in archivos:
        try:
            familia = ImageFont.truetype(archivo).getname()[0]
            # 0x10: la fuente solo se carga para este programa, sin instalarla
            if ctypes.windll.gdi32.AddFontResourceExW(archivo, 0x10, 0):
                return familia
        except (AttributeError, OSError):
            logging.warning("No pude cargar la fuente %s", archivo)
    return "Segoe UI"


def _ventana_flotante(ventana):
    ventana.overrideredirect(True)
    ventana.attributes("-topmost", True)
    try:
        ventana.attributes("-transparentcolor", CLAVE)
    except tk.TclError:
        pass


def _intro(raiz):
    """Reproduce una de las secuencias de intros/ a pantalla completa."""
    carpetas = [c for c in glob.glob(os.path.join(INTROS, "*")) if glob.glob(os.path.join(c, "*.png"))]
    if not (CON_INTRO and carpetas):
        return
    ancho, alto = raiz.winfo_screenwidth(), raiz.winfo_screenheight()
    v = tk.Toplevel(raiz)
    _ventana_flotante(v)
    v.geometry(f"{ancho}x{alto}+0+0")
    lienzo = tk.Canvas(v, width=ancho, height=alto, bg=CLAVE, highlightthickness=0)
    lienzo.pack()
    figura = lienzo.create_image(0, 0, anchor="nw")
    inicio = time.time()
    cuadros = sorted(glob.glob(os.path.join(random.choice(carpetas), "*.png")))
    while not _salir.is_set():
        n = int((time.time() - inicio) * 24)  # se salta cuadros si la PC va lenta
        if n >= len(cuadros):
            break
        im = Image.open(cuadros[n]).convert("RGBA")
        if im.size != (ancho, alto):
            im = im.resize((ancho, alto), Image.NEAREST)
        foto = ImageTk.PhotoImage(_recortar(im), master=v)
        lienzo.itemconfig(figura, image=foto)
        v.update()
        time.sleep(0.01)
    v.destroy()


def _lanzar_efecto(raiz, entorno, clave, cx, cy):
    """Una animación suelta (onda del clic, aura al pensar) centrada en un punto de la pantalla."""
    if not _hay_sprites():
        return
    try:
        fotos = [ImageTk.PhotoImage(_recortar(i), master=raiz) for i in _cuadros(clave, 0)]
        w, h = fotos[0].width(), fotos[0].height()
        v = tk.Toplevel(raiz)
        _ventana_flotante(v)
        v.geometry(f"{w}x{h}+{round(cx - w / 2)}+{round(cy - h / 2)}")
        lienzo = tk.Canvas(v, width=w, height=h, bg=CLAVE, highlightthickness=0)
        lienzo.pack()
        figura = lienzo.create_image(0, 0, anchor="nw")
        entorno.propias.append(v)
    except (tk.TclError, OSError):
        return
    inicio, fps = time.time(), _TIRAS[clave].fps

    def paso():
        n = int((time.time() - inicio) * fps)
        if n >= len(fotos) or _salir.is_set():
            if v in entorno.propias:
                entorno.propias.remove(v)
            v.destroy()
            return
        lienzo.itemconfig(figura, image=fotos[n])
        raiz.after(30, paso)

    paso()


def _medidas_lienzo():
    """Tamaño de la ventana del avatar y y del punto de contacto, para que quepan todas las poses."""
    if _hay_sprites():
        poses = [c for c in _TIRAS if c not in _EFECTOS]
        ancho = max(_info(c)[1] for c in poses)
        arriba = max(_TIRAS[c].contacto * _info(c)[2] for c in poses)
        abajo = max((1 - _TIRAS[c].contacto) * _info(c)[2] for c in poses)
    else:
        w, h = _sustituto("reposo")[0].size
        ancho, arriba, abajo = w, h * C_PIE, h * (1 - C_PIE)
    cy = round(arriba) + MARGEN * 2
    return round(ancho) + MARGEN * 2, cy, cy + round(abajo) + MARGEN


def _ventana():
    global _destino
    raiz = tk.Tk()
    _ventana_flotante(raiz)
    raiz.withdraw()
    if not _imagen_fija:  # la imagen fija no lleva intro
        try:
            _intro(raiz)
        except (OSError, tk.TclError):
            logging.exception("No pude reproducir la intro")
    raiz.deiconify()

    ancho, cy, alto = _medidas_lienzo()
    almacen = _Fotos(raiz)
    entorno = _Entorno(raiz)
    vida = Vida(entorno, time.time(), activa=VIDA and _hay_sprites())
    lienzo = tk.Canvas(raiz, width=ancho, height=alto, bg=CLAVE, highlightthickness=0)
    lienzo.pack()
    figura = lienzo.create_image(0, 0, anchor="nw")
    geom = [None]
    vista = {"px": 0, "py": 0, "fw": ALTO, "fh": ALTO, "c": C_PIE, "oculto": False}
    agarre = [0, 0]
    arrastrando = [False]
    oculto = [False]
    estado_previo = [_estado]

    def agarrar(e):
        agarre[:] = e.x, e.y

    def arrastrar(e):
        arrastrando[0] = True
        vida.mover(e.x_root - agarre[0] + ancho / 2, e.y_root - agarre[1] + cy)

    lienzo.bind("<ButtonPress-1>", agarrar)
    lienzo.bind("<B1-Motion>", arrastrar)
    lienzo.bind("<ButtonRelease-1>", lambda e: arrastrando.__setitem__(0, False))

    def animar():
        global _destino
        ahora = time.time()
        if _salir.is_set():
            vida.cerrar(ahora)
            if vida.fin:
                raiz.destroy()
                return
        if _destino is not None:
            x, _destino = _destino, None
            vida.ir(x, ahora)
        while _efectos:
            clave, ex, ey = _efectos.popleft()
            _lanzar_efecto(raiz, entorno, clave, ex, ey)
        if (EFECTO_PENSAR and _estado == "pensando" and estado_previo[0] != "pensando"
                and not vida.cerrando):
            _lanzar_efecto(raiz, entorno, "forma", vida.pos[0], vida.pos[1] - ALTO * 0.45)
        estado_previo[0] = _estado

        vida.paso(ahora, _hablando.is_set(), _estado, arrastrando[0], entorno.juego(),
                  _musica.is_set())
        clip = vida.clip
        esconder = clip.clave == "nada" or not _visible.is_set()
        if esconder != oculto[0]:
            oculto[0] = esconder
            raiz.withdraw() if esconder else raiz.deiconify()
        vista["oculto"] = esconder

        if clip.clave != "nada":
            en_uso = {(clip.clave, clip.lado)}
            fotos = almacen.get(clip.clave, clip.lado, en_uso)
            fps, total = _TIRAS[clip.clave].fps, len(fotos)
            n = int((ahora - clip.t0) * fps)
            foto = fotos[n % total] if (clip.base or _TIRAS[clip.clave].bucle) else fotos[min(n, total - 1)]
            fw, fh = foto.width(), foto.height()
            c = _TIRAS[clip.clave].contacto
            salto = -abs(math.sin(ahora * 9)) * MARGEN if _hablando.is_set() and vida.modo == "pie" else 0
            lienzo.itemconfig(figura, image=foto)
            lienzo.coords(figura, ancho // 2 - fw // 2, cy - c * fh + salto)
            vista.update(px=vida.pos[0], py=vida.pos[1], fw=fw, fh=fh, c=c)
        gx, gy = round(vida.pos[0] - ancho / 2), round(vida.pos[1] - cy)
        if (gx, gy) != geom[0]:
            raiz.geometry(f"+{gx}+{gy}")
            geom[0] = (gx, gy)
        raiz.after(30, animar)

    globo = tk.Toplevel(raiz)
    globo.withdraw()
    _ventana_flotante(globo)
    entorno.propias.append(globo)
    papel = tk.Canvas(globo, bg=CLAVE, highlightthickness=0)
    papel.pack()
    letra = (_fuente(), 12)
    dibujado, medida = [None], [0, 0]
    cara = [None]
    try:  # la carita de Capri en el globo
        ruta_cara = os.path.join(SPRITES, "face.png")
        if _hay_sprites() and os.path.exists(ruta_cara):
            im = Image.open(ruta_cara).convert("RGBA").resize((44, 44), Image.LANCZOS)
            cara[0] = ImageTk.PhotoImage(_recortar(im), master=raiz)
    except OSError:
        pass

    def dibujar(texto):
        papel.delete("all")
        if len(texto) > 420:
            texto = texto[:417] + "..."
        x0 = 18 + (cara[0].width() + 10 if cara[0] else 0)
        letras = papel.create_text(x0, 14, text=texto, anchor="nw", width=300,
                                   fill="#e8f8ff", font=letra)
        _, _, x2, y2 = papel.bbox(letras)
        w, h, r = x2 + 18, y2 + 14, 16
        puntos = (r, 1, r, 1, w - r, 1, w - r, 1, w, 1, w, r, w, r, w, h - r, w, h - r, w, h,
                  w - r, h, w - r, h, r, h, r, h, 1, h, 1, h - r, 1, h - r, 1, r, 1, r, 1, 1)
        fondo = papel.create_polygon(puntos, smooth=True, fill="#14050c", outline="#ff1048", width=2)
        papel.tag_lower(fondo)
        if cara[0]:
            papel.create_image(14, 14, image=cara[0], anchor="nw")
        papel.config(width=w + 2, height=h + 2)
        return w + 2, h + 2

    def actualizar_globo():
        texto, hasta = _globo
        if _estado == "pensando":  # tres puntos que van apareciendo
            texto, hasta = " ".join("●" * (int(time.time() * 3) % 3 + 1)), 0.0
        if (not texto or _salir.is_set() or not _visible.is_set() or vista["oculto"]
                or (hasta and time.time() > hasta)):
            globo.withdraw()
        else:
            if dibujado[0] != texto:
                medida[:] = dibujar(texto)
                dibujado[0] = texto
            w, h = medida
            # Encima de Capri; si no cabe, debajo. Nunca fuera de la pantalla
            x = vista["px"] + ALTO * 0.3 - w
            y = vista["py"] - vista["c"] * vista["fh"] - h - 4
            if y < 0:
                y = vista["py"] + (1 - vista["c"]) * vista["fh"] + 4
            x = max(0, min(x, raiz.winfo_screenwidth() - w))
            globo.geometry(f"{w}x{h}+{round(x)}+{round(y)}")
            globo.deiconify()
        raiz.after(60, actualizar_globo)

    animar()
    actualizar_globo()
    raiz.mainloop()


def _correr():
    try:
        _ventana()
    except Exception:
        logging.exception("El avatar falló; Jarvis sigue sin él")
    finally:
        gc.collect()  # Tk debe liberarse en este mismo hilo


def iniciar(imagen=None):
    """imagen: ruta de una imagen fija; sin ella, el avatar animado de siempre."""
    global _hilo, _imagen_fija
    _imagen_fija = imagen
    _hilo = threading.Thread(target=_correr, daemon=True)
    _hilo.start()


def hablando(activo):
    _hablando.set() if activo else _hablando.clear()


def estado(nombre):
    """reposo, escuchando o pensando."""
    global _estado
    _estado = nombre


def mostrar(texto):
    """Pone el texto en el globo."""
    global _globo
    _globo = (texto, 0.0)


def fin_de_respuesta():
    """El globo se queda unos segundos más, según lo largo del texto."""
    global _globo
    texto = _globo[0]
    _globo = (texto, time.time() + min(3 + len(texto) / 30, 12))


def ir_junto_a(x, y):
    """Camina hasta quedar al lado de un punto de la pantalla sin taparlo."""
    global _destino
    _destino = x + 40 if x < 400 else max(x - ALTO, 0)


def musica(activo):
    """Avisa de que suena música: sentada en una ventana la mece, de pie baila."""
    _musica.set() if activo else _musica.clear()


def clic(x, y):
    """Muestra la onda del clic en un punto de la pantalla (llámala cuando Capri haga clic)."""
    _efectos.append(("clic", x, y))


@contextmanager
def apartado():
    """Se esconde un momento para no salir en la captura ni recibir el clic."""
    _visible.clear()
    time.sleep(0.15)
    try:
        yield
    finally:
        _visible.set()


def cerrar():
    _salir.set()
    if _hilo:
        _hilo.join(timeout=3)