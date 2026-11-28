from openai import BadRequestError, OpenAI

from ajustes import A

MODELO = A.ia_modelo
if not MODELO:
    raise SystemExit("Falta OPENROUTER_MODEL en el .env")

# Modelos de respaldo (separados por coma). Si el principal falla,
# OpenRouter prueba el siguiente en la misma petición.
RESPALDO = list(A.ia_respaldo)

cliente = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=A.ia_clave,
    timeout=30,
    max_retries=0,
    default_headers={"X-Title": "Capri"},
)

# Intenta desactivar el pensamiento largo para ir rápido.
# Si el modelo no lo acepta, se quita solo.
_EXTRA = {"reasoning": {"enabled": False}}

def _body():
    body = dict(_EXTRA)
    body["provider"] = {"sort": "latency"}  # el proveedor que responda antes
    if RESPALDO:
        body["models"] = [MODELO] + RESPALDO
    return body

def crear(**kwargs):
    global _EXTRA
    try:
        return cliente.chat.completions.create(model=MODELO, extra_body=_body(), **kwargs)
    except BadRequestError:
        if not _EXTRA:
            raise
        _EXTRA = {}
        return cliente.chat.completions.create(model=MODELO, extra_body=_body(), **kwargs)