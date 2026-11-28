"""Todos los ajustes de Capri en un solo sitio.

Se leen del .env. Cada ajuste puede llamarse CAPRI_<NOMBRE>; los nombres antiguos
JARVIS_<NOMBRE> siguen funcionando para no romper un .env existente.
Las claves de proveedores (OPENROUTER_*, FISH_API_KEY) conservan su nombre.
"""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

VOZ_FISH_DEFECTO = "0a56e85c27c6490caf07bf61d2a229f0"
_NO = {"0", "false", "no", "off", "apagado"}


class AjusteInvalido(Exception):
    """Un valor del .env no tiene sentido (por ejemplo, texto donde va un número)."""


def _texto(env, nombre, defecto=""):
    for clave in (f"CAPRI_{nombre}", f"JARVIS_{nombre}"):
        valor = (env.get(clave) or "").strip()
        if valor:
            return valor
    return defecto


def _numero(env, nombre, defecto):
    bruto = _texto(env, nombre)
    if not bruto:
        return defecto
    try:
        return float(bruto.replace(",", "."))
    except ValueError:
        raise AjusteInvalido(f"CAPRI_{nombre}='{bruto}' no es un número. Revisa el .env.") from None


def _activo(env, nombre, defecto):
    """Encendido salvo que valga 0/false/no/off. Cualquier otro texto cuenta como encendido."""
    bruto = _texto(env, nombre)
    return defecto if not bruto else bruto.lower() not in _NO


@dataclass(frozen=True)
class Ajustes:
    # --- Audio ---
    entrada: str              # tu micrófono; vacío = el predeterminado de Windows
    salida_pc: str            # tus audífonos; vacío = el predeterminado de Windows
    salida_llamada: str       # por dónde habla en la llamada (el cable de Discord)
    entrada_llamada: str      # audio de Discord para oír a los demás; vacío = no los oye
    llamada: bool             # arranca ya en modo llamada
    hablar: bool              # False = solo texto en pantalla
    modo_voz: bool            # False = escribe en vez de hablar
    # --- Reconocimiento de voz ---
    depurar: bool             # indicadores de volumen en consola
    hotwords_apps: bool       # añadir a Whisper los nombres de los accesos del escritorio
    umbral_min: float
    umbral_max: float
    silencio_fin: float       # súbelo si te corta a mitad de frase
    espera_max: float
    frase_max: float
    voz_min: float
    whisper_modelo: str       # tiny, base, small... (más pequeño = más rápido)
    whisper_dispositivo: str  # cpu o cuda (GPU NVIDIA)
    whisper_hilos: int
    # --- Activación ---
    activacion: bool          # False = responde siempre, sin decir "hey capri"
    ventana_s: float          # segundos despierta tras hablarle
    saludo_llamada: str       # vacío = el saludo por defecto
    # --- Voz de Capri ---
    voz_fish: str             # id de voz de Fish Audio
    # --- Avatar ---
    avatar: bool
    avatar_alto: int
    avatar_intro: bool
    fuente: str               # fragmento del nombre de la fuente de fonts/ que se prefiere
    # --- Proveedor de IA ---
    ia_modelo: str
    ia_respaldo: tuple
    ia_clave: str
    fish_clave: str


def leer(env):
    """Construye los ajustes a partir de un diccionario de variables (normalmente os.environ)."""
    return Ajustes(
        entrada=_texto(env, "ENTRADA"),
        salida_pc=_texto(env, "SALIDA_PC"),
        salida_llamada=_texto(env, "SALIDA", "CABLE Input"),
        entrada_llamada=_texto(env, "ENTRADA_LLAMADA"),
        llamada=_texto(env, "LLAMADA", "0") == "1",
        hablar=_activo(env, "HABLAR", True),
        modo_voz=_activo(env, "MODO_VOZ", True),
        depurar=_activo(env, "DEPURAR", True),
        hotwords_apps=_activo(env, "HOTWORDS_APPS", True),
        umbral_min=_numero(env, "UMBRAL_MIN", 0.01),
        umbral_max=_numero(env, "UMBRAL_MAX", 0.05),
        silencio_fin=_numero(env, "SILENCIO_FIN", 0.7),
        espera_max=_numero(env, "ESPERA_MAX", 10.0),
        frase_max=_numero(env, "FRASE_MAX", 15.0),
        voz_min=_numero(env, "VOZ_MIN", 0.4),
        whisper_modelo=_texto(env, "WHISPER_MODELO", "small"),
        whisper_dispositivo=_texto(env, "WHISPER_DISPOSITIVO", "cpu").lower(),
        whisper_hilos=int(_numero(env, "WHISPER_HILOS", 4)),
        activacion=_activo(env, "ACTIVACION", True),
        ventana_s=_numero(env, "VENTANA_S", 12.0),
        saludo_llamada=_texto(env, "SALUDO_LLAMADA"),
        voz_fish=_texto(env, "VOZ_FISH", VOZ_FISH_DEFECTO),
        avatar=_activo(env, "AVATAR", True),
        avatar_alto=int(_numero(env, "AVATAR_ALTO", 260)),
        avatar_intro=_activo(env, "AVATAR_INTRO", True),
        fuente=_texto(env, "FUENTE"),
        ia_modelo=(env.get("OPENROUTER_MODEL") or "").strip(),
        ia_respaldo=tuple(m.strip() for m in (env.get("OPENROUTER_RESPALDO") or "").split(",") if m.strip()),
        ia_clave=(env.get("OPENROUTER_API_KEY") or "").strip(),
        fish_clave=(env.get("FISH_API_KEY") or "").strip(),
    )


def problemas(a):
    """Lista de cosas que impiden arrancar (vacía = todo bien)."""
    lista = []
    if not a.ia_modelo:
        lista.append("Falta OPENROUTER_MODEL en el .env")
    if not a.ia_clave:
        lista.append("Falta OPENROUTER_API_KEY en el .env")
    if a.umbral_min >= a.umbral_max:
        lista.append("CAPRI_UMBRAL_MIN debe ser menor que CAPRI_UMBRAL_MAX")
    if a.whisper_dispositivo not in ("cpu", "cuda"):
        lista.append("CAPRI_WHISPER_DISPOSITIVO debe ser cpu o cuda")
    return lista


load_dotenv()
A = leer(os.environ)
