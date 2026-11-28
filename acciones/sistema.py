from datetime import datetime


def hora_actual() -> str:
    """Devuelve la fecha y hora actuales."""
    return datetime.now().strftime("%A %d/%m/%Y, %H:%M")