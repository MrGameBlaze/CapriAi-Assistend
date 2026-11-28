import pyautogui


def subir_volumen(pasos: int = 5) -> str:
    """Sube el volumen del sistema. Cada paso equivale a 2%."""
    pyautogui.press("volumeup", presses=pasos)
    return "Volumen subido."


def bajar_volumen(pasos: int = 5) -> str:
    """Baja el volumen del sistema. Cada paso equivale a 2%."""
    pyautogui.press("volumedown", presses=pasos)
    return "Volumen bajado."


def silenciar() -> str:
    """Silencia o reactiva el sonido del sistema."""
    pyautogui.press("volumemute")
    return "Listo."