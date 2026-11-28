import base64
import io

import mss
from PIL import Image

from core.cliente import crear


def _captura_b64():
    with mss.mss() as sct:
        img = sct.grab(sct.monitors[1])
    im = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")
    im.thumbnail((1280, 1280))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=70)
    return base64.b64encode(buf.getvalue()).decode()


def ver_pantalla(pregunta="Describe brevemente qué se ve en la pantalla."):
    b64 = _captura_b64()
    r = crear(
        max_tokens=300,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": pregunta + " Responde en español, breve."},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ],
        }],
    )
    return r.choices[0].message.content or "No pude ver nada."

def ver_llamada():
    """Solo para el modo llamada: lee de Discord quién está conectado y quién habla."""
    b64 = _captura_b64()
    pregunta = (
        "Si se ve una llamada de voz de Discord, di solo los nombres de las personas "
        "conectadas al canal de voz, separados por comas, y cuál está hablando ahora si "
        "tiene el círculo verde. No describas nada más ni leas ningún otro contenido de la "
        "pantalla. Si no se ve la lista de la llamada, responde exactamente: no veo la lista "
        "de la llamada."
    )
    r = crear(
        max_tokens=150,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": pregunta},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ],
        }],
    )
    return r.choices[0].message.content or "no veo la lista de la llamada"