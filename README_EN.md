[*Leer en Español*](README.md)

# NATALY Vision SDK 🛸

**Autonomous computer vision system for search and rescue (SAR) drones.**

NATALY is a Software Development Kit (SDK) designed to empower low-cost drones with artificial intelligence. It uses lightweight models (YOLOv8 TFLite) to detect people in real-time, without the need for an internet connection, processing everything onboard (Edge Computing).

## 📊 Performance and Stress Tests (Benchmark)

The SDK has been validated on a cloud Linux server (OneCompiler `aarch64`, 4 vCPUs, Python 3.13.5, equivalent to a Raspberry Pi 4) processing at **640×360** resolution (`umbral=0.5`, `intervalo_tracker=2`) with the following results:

| Operation Mode | Time per frame | Speed (FPS) | Recommended Use |
| :--- | :--- | :--- | :--- |
| **Normal (Pure Inference)** | 69.66 ms | **14.36 FPS** | Standard patrol at low altitude (frame-by-frame detection). |
| **Long Distance (Slicing)** | 276.37 ms | **3.62 FPS** | Stationary flight (HOLD), search above 12 meters (4 tiles + global NMS). |
| **Normal with IoU Tracker (effective)** | 38.37 ms | **26.06 FPS** | Real operation when a target is already tracked (skips 1 of every 2 inferences). |
| **End-to-end Video (Tracker active)** | 38.15 ms | **26.21 FPS** | Full pipeline: video capture, resize to 640×360, and continuous tracking. |

> **Note:** On Termux/Android the FPS may be lower due to power saving and OpenCV/TFLite optimization limits. To reproduce these tests on Linux, run `python benchmark.py`.

## 🚀 Key Features

* **Single-command startup:** Launches vision, flight control, and dashboard simultaneously.
* **Safety & Fail-safe:**
  * **Heartbeat Watchdog:** If the MAVLink connection is lost for more than 3 seconds, it automatically engages safe mode (RTL - Return to Launch).
  * **Hard flight limits:** Rejects descents below 1 m, unsafe maximum altitudes, or inconsistent altitude jumps.
  * **Command confirmation:** Waits for `COMMAND_ACK` from Pixhawk with a timeout.
  * **Audit black box:** Logs every sent command into `audit_log.jsonl` with UTC timestamp, reason, altitude, and latency.
  * **Emergency stop:** Dashboard button and `emergency_stop()` method that forces safe mode and blocks automatic commands until manually resumed.
* **Altitude Logic & Optimized Vision:**
  * Automatically enables long-distance mode (4-slice tiling) when the drone is above 12 meters.
  * **Lightweight IoU Tracker:** Assigns stable IDs to detected people and skips heavy inference on alternate frames when a target is already tracked, increasing FPS.
  * **Temporal confirmation:** Requires a person to be detected over several consecutive frames (configurable) before acting, preventing false positives.
  * **Complete evidence:** Upon confirming a target, saves `evidencia_rescate.jpg` (HUD image) and `evidencia_rescate.json` with telemetry metadata and timestamp.
* **MAVLink Communication:** Sends real commands to Pixhawk (ArduPilot) autopilots and supports explicit simulation mode.
* **Integrated Web Dashboard:** Flask interface served with **Waitress**, displaying telemetry (battery, altitude, mode, heading), live HUD video, an emergency stop button, and a resume patrol button.
* **100% Offline:** Operates without internet at the edge (Edge Computing).

## 🖼️ Dashboard Screenshot (HUD)

![NATALY Vision HUD](docs/hud_dashboard.jpg)

## 🗺️ System Architecture

Main flow: `Camera -> nataly_vision.py -> main.py -> Web Dashboard and control_mavlink.py`.

```mermaid
flowchart TD
    A["Camera or Video 640x360"] --> B["nataly_vision.py - YOLOv8 TFLite + NMS + IoU Tracker + Slicing"]
    B --> C["main.py - Producer thread + Temporal confirmation + Safe state"]
    C --> D["Web Dashboard - Flask + Waitress"]
    C --> E["control_mavlink.py - Heartbeat Watchdog + Hard limits + Audit"]
    E -->|MAVLink commands| F["Pixhawk / ArduPilot / mock_pixhawk"]
    F -->|Heartbeat and COMMAND_ACK| E
    E --> G["audit_log.jsonl"]
    C --> H["evidencia_rescate.jpg and .json"]
```

### 🌡️ Automatic Thermal Mode by Light Level

NATALY can automatically switch between RGB and thermal camera based on ambient light (night search or collapsed buildings):

* **Light measurement:** computes mean brightness (`0..255`) of each RGB frame.
* **Hysteresis and confirmation:** enables thermal mode when brightness falls below `umbral_luz_termica` (default `55`) for `frames_confirmacion_termica` consecutive frames; switches back to RGB when brightness exceeds `umbral_luz_salir_termica` (default `85`).
* **Thermal preprocessing:** converts 1-channel or 16-bit inputs to 3-channel `uint8`, applies **CLAHE** for silhouette contrast, and a configurable false-color map (`INFERNO`, `JET`, `HOT`, `BONE`, `TURBO`, `GRAY`).
* **Optional model:** if `modelo_termico` points to a thermal-trained `.tflite`, it is used automatically; otherwise `yolov8n.tflite` runs on the enhanced image.
* **Evidence and HUD:** dashboard shows `🌡️ TÉRMICA` and `LUZ`; on detection in thermal mode it saves `evidencia_rescate.jpg`, `evidencia_termica.jpg`, and `evidencia_rescate.json` with `"modo_termico": true`.

New parameters in `config.json`:

    "modo_termico": "auto",
    "fuente_termica": "termica_raw.jpg",
    "modelo_termico": "",
    "umbral_luz_termica": 55.0,
    "umbral_luz_salir_termica": 85.0,
    "frames_confirmacion_termica": 5,
    "termico_clahe": true,
    "termico_colormap": "INFERNO"

## ⚙️ Configuration (`config.json`)

You can adjust system behavior by editing `config.json`:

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

* `umbral_confianza`: Minimum confidence (0.0 to 1.0) to accept a detection.
* `video_fuente`: Video file (e.g. `"people-detection.mp4"`) or camera index (`0`).
* `confirmaciones_deteccion`: Consecutive frames required to confirm a target.
* `altitud_modo_largo`: Altitude above which long-distance slicing activates.
* `altitud_descenso_objetivo`: Altitude to descend to upon confirming a person.
* `intervalo_inferencia_con_objetivo`: Run inference every N frames when a target is already being tracked.

## 🐳 Docker Installation (Recommended)

If you don't want to worry about manual dependency installation, use Docker. The image includes a `HEALTHCHECK`, runs as a non-root user, and starts in simulation mode by default (`SIMULATION_MODE=true`).

Step 1: Build the image (don't forget the dot at the end).

    docker build -t nataly-vision .

Step 2: Run the container exposing the dashboard port (5000). For a real camera and physical drone, set `SIMULATION_MODE=false` and pass the device:

    docker run -it -p 5000:5000 -e SIMULATION_MODE=true nataly-vision

Then open in your browser: `http://127.0.0.1:5000`

## 💻 Manual Installation (Termux / Linux)

If you prefer to run it directly on your system:

Step 1: Clone the repository.

    git clone https://github.com/elvismigueles59-collab/Strodef-.git
    cd Strodef-

Step 2: Install system dependencies (Termux only).

    pkg install python python-pip opencv-python-numpy termux-api libxml2 libxslt -y

Step 3: Install Python libraries.

    pip install -r requirements.txt

Step 4: Run the system.

* **Simulation mode (no physical drone or camera):**

      SIMULATION_MODE=true python main.py

* **Real mode (connected to Pixhawk via MAVLink):**

      SIMULATION_MODE=false python main.py

Open the dashboard in your browser: `http://127.0.0.1:5000`

## 🧪 Automated Tests

The project includes unit tests to verify safety measures (altitude limits, fail-safe, command blocking, and configuration validation) without requiring hardware:

    python -m unittest discover -s tests -v

All 24 tests should pass (`OK`).

### MAVLink & Fail-safe Integration Tests (no physical drone required)

Includes `mock_pixhawk.py`, a lightweight UDP Pixhawk simulator (`127.0.0.1:14550`) to validate real MAVLink command sending and the heartbeat watchdog:

1. Terminal 1: `python mock_pixhawk.py`
2. Terminal 2: `SIMULATION_MODE=false python -c "from control_mavlink import ControlDron; d=ControlDron(simulation=False); print(d.hold('test'))"`

After 4 seconds without heartbeats, the `ControlDron` watchdog automatically engages safe `RTL` mode (mode 6) and logs the event to `audit_log.jsonl`.

## 📬 Contact & Collaboration

Do you have questions, suggestions, or want to collaborate on the project?

You can contact me directly via email:

* **Email:** elvismigueles59@gmail.com
