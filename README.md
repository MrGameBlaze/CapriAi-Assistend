# Capri

Capri es un asistente de escritorio para Windows que combina interacción por voz o texto, reconocimiento de voz, respuestas de un proveedor de IA compatible con OpenAI (configurado para OpenRouter), síntesis de voz y automatización local.

## Funcionalidades principales

- Activación por palabra clave y ventana de conversación.
- Conversación por voz o modo texto.
- Reconocimiento de voz mediante Faster-Whisper.
- Respuesta de IA con modelos configurables de OpenRouter y modelos de respaldo.
- Síntesis de voz con Fish Audio y voz de respaldo Edge TTS.
- Avatar animado o imagen fija, según los recursos/configuración disponibles.
- Herramientas de escritorio: aplicaciones, ventanas, pantalla, archivos, volumen y sitios web.
- Modo llamada con un conjunto de herramientas restringido.
- Memoria local opcional para notas y patrones de uso.

## Requisitos

- Windows (varias acciones están orientadas a Windows).
- Python 3.10+ recomendado.
- Micrófono y dispositivos de audio configurados si se usa el modo voz.
- Claves de OpenRouter y, opcionalmente, Fish Audio.

## Instalación

1. Descarga o clona el proyecto.
2. Instala Python y crea un entorno virtual:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Instala dependencias:

   ```powershell
   pip install -r requirements.txt
   ```
4. Copia `.env.example` como `.env` y completa los valores que correspondan.
5. Ejecuta:

   ```powershell
   python main.py
   ```

## Configuración

La configuración está centralizada en `ajustes.py` y se carga desde `.env`. Los ajustes del asistente pueden usar el prefijo `CAPRI_`; se mantienen aliases `JARVIS_` para compatibilidad con configuraciones antiguas. Las claves del proveedor conservan sus nombres.

Variables mínimas:

- `OPENROUTER_MODEL`: identificador del modelo.
- `OPENROUTER_API_KEY`: clave de OpenRouter.

Opcionales:

- `OPENROUTER_RESPALDO`: modelos de respaldo separados por coma.
- `FISH_API_KEY`: API key de Fish Audio.
- `CAPRI_MODO_VOZ`, `CAPRI_HABLAR`, `CAPRI_ACTIVACION`, `CAPRI_AVATAR` y otros ajustes descritos en `.env.example`.

No compartas el archivo `.env`: contiene secretos y preferencias locales.

## Tests

Desde la raíz del proyecto:

```powershell
python -m pytest -q
```

Los tests cubren componentes de activación, ajustes, herramientas, aplicaciones, comandos, ventanas y verificaciones. Los tests no sustituyen las pruebas de audio, hardware y automatización en el equipo real.

## Estructura

- `main.py`: punto de entrada y ciclo principal.
- `ajustes.py`: carga, validación y centralización de ajustes.
- `core/`: lógica central (IA, voz, escucha, activación, memoria, avatar, configuración de dispositivos y música).
- `acciones/`: funciones de automatización local.
- `herramientas/`: registro, políticas y despacho de herramientas hacia el modelo.
- `tests/`: pruebas automatizadas.
- `fonts/`: recursos tipográficos.
- `avatar.png`: recurso de avatar fijo/provisional.
- `logs/`: salida de registro, generada al ejecutar.
- `memoria.json`: memoria local, generada o modificada durante la ejecución.

Los directorios `intros/` e `sprites/` (o sus variantes de nombre) no se distribuyen en este paquete, de acuerdo con el alcance solicitado. Si la configuración requiere las animaciones originales, deberán colocarse localmente; el código incluye mecanismos de fallback.