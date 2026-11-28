"""Detecta cuando la IA dice que está haciendo algo sin haber llamado a ninguna herramienta."""
import re

from herramientas.politicas import plano

_PROMESA = re.compile(
    r"^\W*(buscando|abriendo|ejecutando|cerrando|lanzando|iniciando|arrancando|escribiendo|"
    r"voy a (abrir|buscar|cerrar|ejecutar|lanzar|iniciar)|ahora (abro|busco|cierro|ejecuto|lanzo)|"
    r"ya (lo )?(abri|cerre|ejecute|lance|busque)|listo[, ]+(abierto|cerrado|ejecutado))"
)

AVISO = ("(Aviso del sistema) Dijiste que ibas a hacer algo pero no llamaste a ninguna herramienta. "
         "Llámala ahora, o di con sinceridad que no puedes hacerlo.")


def promete_accion(texto):
    return bool(_PROMESA.search(plano(texto or "")))
