[*Read this in English*](README_EN.md)

# NATALY Vision SDK 🛸

**Sistema de visión artificial autónomo para drones de búsqueda y rescate (SAR).**

NATALY es un SDK (Software Development Kit) diseñado para dotar de inteligencia a drones de bajo costo. Utiliza modelos ligeros (YOLOv8 TFLite) para detectar personas en tiempo real, sin necesidad de conexión a internet, procesando todo a bordo (Edge Computing).

## 📊 Rendimiento y Pruebas de Estrés (Benchmark)

El SDK ha sido validado en un servidor Linux en la nube (OneCompiler `aarch64`, 4 vCPU, Python 3.13.5, equivalente a una Raspberry Pi 4) procesando a resolución **640×360** (`umbral=0.5`, `intervalo_tracker=2`) con los siguientes resultados:

| Modo de Operación | Tiempo por fotograma | Velocidad (FPS) | Uso Recomendado |
| :--- | :--- | :--- | :--- |
| **Normal (Inferencia pura)** | 69.66 ms | **14.36 FPS** | Patrulla estándar a baja altitud (detección fotograma a fotograma). |
| **Larga Distancia (Slicing)** | 276.37 ms | **3.62 FPS** | Vuelo estacionario (HOLD), búsqueda a más de 12 metros (4 recortes + NMS global). |
| **Normal con Tracker IoU (efectivo)** | 38.37 ms | **26.06 FPS** | Operación real cuando ya hay un objetivo rastreado (salta 1 de cada 2 inferencias). |
| **Video end-to-end (Tracker activo)** | 38.15 ms | **26.21 FPS** | Flujo completo: lectura de video, redimensionado a 640×360 y seguimiento continuo. |

> **Nota:** En Termux/Android los FPS pueden ser menores por el ahorro de energía y las limitaciones de OpenCV/TFLite en el dispositivo. Para reproducir estas pruebas en Linux ejecuta `python benchmark.py`.

## 🚀 Características Principales

* **Arranque en un solo comando:** Inicia visión, control de vuelo y dashboard simultáneamente.
* **Seguridad y Fail-safe:**
  * **Watchdog de Heartbeat:** Si se pierde la conexión MAVLink por más de 3 segundos, activa automáticamente el modo seguro (RTL - Return to Launch).
  * **Límites duros de vuelo:** Rechaza descensos por debajo de 1 m, alturas máximas no seguras o saltos de altitud incoherentes.
  * **Confirmación de comandos:** Espera el acuse de recibo (COMMAND_ACK) del Pixhawk con timeout.
  * **Caja negra de auditoría:** Registra cada comando enviado en `audit_log.jsonl` con fecha UTC, motivo, altitud y latencia.
  * **Parada de emergencia:** Botón en el dashboard y método `emergency_stop()` que fuerza modo seguro y bloquea comandos automáticos hasta reanudar manualmente.
* **Lógica de Altitud y Visión Optimizada:**
  * Activa el modo de larga distancia (slicing en 4 recortes) automáticamente cuando el dron supera los 12 metros.
  * **Tracker ligero por IoU:** Asigna IDs estables a las personas detectadas y evita ejecutar la inferencia pesada en todos los fotogramas cuando ya hay un objetivo rastreado.
  * **Confirmación temporal:** Exige que una persona sea detectada durante varios fotogramas consecutivos (configurable) antes de actuar, evitando falsos positivos.
  * **Evidencias completas:** Al confirmar un objetivo, guarda `evidencia_rescate.jpg` (imagen con HUD) y `evidencia_rescate.json` con metadatos de telemetría y fecha.
* **Comunicación MAVLink:** Envía comandos reales a autopilotos Pixhawk (ArduPilot) y soporta modo simulación explícito.
* **Dashboard Web Integrado:** Interfaz en Flask servida con **Waitress**, con telemetría (batería, altitud, modo, dirección), video en vivo con HUD, botón de parada de emergencia y botón para reanudar patrulla.
* **100% Offline:** Funciona sin internet en el borde (Edge Computing).

## 🖼️ Captura del Dashboard (HUD)

![HUD NATALY Vision](docs/hud_dashboard.jpg)

## 🗺️ Arquitectura del Sistema

Flujo principal: `Cámara -> nataly_vision.py -> main.py -> Dashboard Web y control_mavlink.py`.

```mermaid
flowchart TD
    A["Camara o Video 640x360"] --> B["nataly_vision.py - YOLOv8 TFLite + NMS + Tracker IoU + Slicing"]
    B --> C["main.py - Hilo productor + Confirmacion temporal + Estado seguro"]
    C --> D["Dashboard Web - Flask + Waitress"]
    C --> E["control_mavlink.py - Watchdog Heartbeat + Limites + Auditoria"]
    E -->|Comandos MAVLink| F["Pixhawk / ArduPilot / mock_pixhawk"]
    F -->|Heartbeat y COMMAND_ACK| E
    E --> G["audit_log.jsonl"]
    C --> H["evidencia_rescate.jpg y .json"]
```

### 🌡️ Modo Térmico Automático por Nivel de Luz

NATALY puede alternar automáticamente entre cámara RGB y térmica según la iluminación del entorno (búsqueda nocturna o edificios derrumbados):

* **Medición de luz:** calcula el brillo medio (`0..255`) de cada fotograma RGB.
* **Histéresis y confirmación:** activa la térmica si la luz baja de `umbral_luz_termica` (por defecto `55`) durante `frames_confirmacion_termica` fotogramas; vuelve a RGB si supera `umbral_luz_salir_termica` (por defecto `85`).
* **Preprocesado térmico:** convierte imágenes de 1 canal o 16 bits a 3 canales `uint8`, aplica **CLAHE** para resaltar siluetas y un mapa de falso color configurable (`INFERNO`, `JET`, `HOT`, `BONE`, `TURBO`, `GRAY`).
* **Modelo opcional:** si defines `modelo_termico` con un `.tflite` entrenado en térmicas, lo usa automáticamente; si no, emplea `yolov8n.tflite` sobre la imagen mejorada.
* **Evidencias e HUD:** el dashboard muestra la etiqueta `🌡️ TÉRMICA` y el valor `LUZ`; al detectar en térmico guarda `evidencia_rescate.jpg`, `evidencia_termica.jpg` y `evidencia_rescate.json` con `"modo_termico": true`.

Parámetros nuevos en `config.json`:

    "modo_termico": "auto",
    "fuente_termica": "termica_raw.jpg",
    "modelo_termico": "",
    "umbral_luz_termica": 55.0,
    "umbral_luz_salir_termica": 85.0,
    "frames_confirmacion_termica": 5,
    "termico_clahe": true,
    "termico_colormap": "INFERNO"

## ⚙️ Configuración (`config.json`)

Puedes ajustar el comportamiento del sistema editando `config.json`:

    {
      "umbral_confianza": 0.5,
      "camara_id": 0,
      "tiempo_espera_segundos": 3,
      "video_fuente": "people-detection.mp4",
      "confirmaciones_deteccion": 3,
      "altitud_modo_largo": 12.0,
      "altitud_descenso_objetivo": 10.0,
      "intervalo_inferencia_con_objetivo": 2
    }

* `umbral_confianza`: Confianza mínima (0.0 a 1.0) para aceptar una detección.
* `video_fuente`: Archivo de video (ej. `"people-detection.mp4"`) o número de cámara (`0`).
* `confirmaciones_deteccion`: Fotogramas consecutivos necesarios para confirmar objetivo.
* `altitud_modo_largo`: Altitud a partir de la cual se activa el slicing de larga distancia.
* `altitud_descenso_objetivo`: Altitud a la que desciende al confirmar una persona.
* `intervalo_inferencia_con_objetivo`: Cada cuántos fotogramas ejecutar la IA cuando ya hay seguimiento activo.

## 🐳 Instalación con Docker (Recomendada)

Si no quieres preocuparte por instalar dependencias manualmente, usa Docker. La imagen incluye `HEALTHCHECK`, usuario no-root y arranca por defecto en modo simulación (`SIMULATION_MODE=true`).

Paso 1: Construye la imagen (no olvides el punto al final).

    docker build -t nataly-vision .

Paso 2: Ejecuta el contenedor exponiendo el puerto del dashboard (5000). Para usar cámara real y dron físico, ajusta `SIMULATION_MODE=false` y pasa el dispositivo:

    docker run -it -p 5000:5000 -e SIMULATION_MODE=true nataly-vision

Luego abre en tu navegador: `http://127.0.0.1:5000`

## 💻 Instalación Manual (Termux / Linux)

Si prefieres correrlo directamente en tu sistema:

Paso 1: Clona el repositorio.

    git clone https://github.com/elvismigueles59-collab/Strodef-.git
    cd Strodef-

Paso 2: Instala las dependencias del sistema (solo en Termux).

    pkg install python python-pip opencv-python-numpy termux-api libxml2 libxslt -y

Paso 3: Instala las librerías de Python.

    pip install -r requirements.txt

Paso 4: Ejecuta el sistema.

* **Modo simulación (sin dron físico ni cámara):**

      SIMULATION_MODE=true python main.py

* **Modo real (conectado a Pixhawk por MAVLink):**

      SIMULATION_MODE=false python main.py

Abre el dashboard en el navegador: `http://127.0.0.1:5000`

## 🧪 Pruebas Automáticas

El proyecto incluye pruebas unitarias para verificar las medidas de seguridad (límites de altitud, fail-safe, bloqueo de comandos y validación de configuración) sin necesidad de hardware:

    python -m unittest discover -s tests -v

Deben pasar las 24 pruebas (`OK`).

### Pruebas de Integración MAVLink y Fail-safe (sin dron físico)

Incluye `mock_pixhawk.py`, un simulador ligero de Pixhawk por UDP (`127.0.0.1:14550`) que permite validar el envío real de comandos MAVLink y el watchdog de heartbeat:

1. En una terminal: `python mock_pixhawk.py`
2. En otra terminal: `SIMULATION_MODE=false python -c "from control_mavlink import ControlDron; d=ControlDron(simulation=False); print(d.hold('test'))"`

Tras 4 segundos sin heartbeats, el watchdog de `ControlDron` activa automáticamente el modo seguro `RTL` (modo 6) y registra el evento en `audit_log.jsonl`.

## 📬 Contacto y Colaboración

¿Tienes preguntas, sugerencias o quieres colaborar en el proyecto?

Puedes contactarme directamente a través de mi correo electrónico:

* **Email:** elvismigueles59@gmail.com
