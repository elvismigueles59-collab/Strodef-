"""
main.py — Orquestador de NATALY Vision SDK
Fase 1 + Fase 2: Control seguro, estado thread-safe, validación de config,
confirmación temporal de detecciones, evidencias con metadatos y Waitress.
"""

import os
import json
import time
import threading
from dataclasses import dataclass
from datetime import datetime, timezone

import cv2
from flask import Flask, render_template, Response, jsonify

from nataly_vision import detectar_personas
from control_mavlink import ControlDron

# ---------------------------------------------------------------------------
# Configuración validada
# ---------------------------------------------------------------------------

@dataclass
class Configuracion:
    umbral_confianza: float = 0.5
    camara_id: int = 0
    tiempo_espera_segundos: int = 3
    video_fuente: str = "people-detection.mp4"
    confirmaciones_deteccion: int = 3
    altitud_modo_largo: float = 12.0
    altitud_descenso_objetivo: float = 10.0


def cargar_configuracion(path: str = "config.json") -> Configuracion:
    """Lee config.json, valida rangos y rellena defaults si faltan claves."""
    if not os.path.exists(path):
        print(f"[CONFIG] No existe {path}; usando valores por defecto.")
        return Configuracion()

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise RuntimeError(f"Error leyendo {path}: {e}") from e

    if not isinstance(data, dict):
        raise ValueError("config.json debe contener un objeto JSON")

    umbral = float(data.get("umbral_confianza", 0.5))
    camara_id = int(data.get("camara_id", 0))
    espera = int(data.get("tiempo_espera_segundos", 3))
    video_fuente = str(data.get("video_fuente", "people-detection.mp4"))
    confirmaciones = int(data.get("confirmaciones_deteccion", 3))
    altitud_largo = float(data.get("altitud_modo_largo", 12.0))
    altitud_descenso = float(data.get("altitud_descenso_objetivo", 10.0))

    if not (0.0 <= umbral <= 1.0):
        raise ValueError(f"umbral_confianza fuera de rango [0,1]: {umbral}")
    if camara_id < 0:
        raise ValueError(f"camara_id inválido: {camara_id}")
    if espera <= 0:
        raise ValueError(f"tiempo_espera_segundos debe ser > 0: {espera}")
    if confirmaciones < 1:
        raise ValueError(f"confirmaciones_deteccion debe ser >= 1: {confirmaciones}")
    if altitud_descenso < 1.0:
        raise ValueError(f"altitud_descenso_objetivo debe ser >= 1m: {altitud_descenso}")

    return Configuracion(
        umbral_confianza=umbral,
        camara_id=camara_id,
        tiempo_espera_segundos=espera,
        video_fuente=video_fuente,
        confirmaciones_deteccion=confirmaciones,
        altitud_modo_largo=altitud_largo,
        altitud_descenso_objetivo=altitud_descenso,
    )


# ---------------------------------------------------------------------------
# Estado compartido (protegido con Lock)
# ---------------------------------------------------------------------------

app = Flask(__name__)
estado_lock = threading.Lock()
frame_global = None
telemetria_global = {}
dron_global = None


# ---------------------------------------------------------------------------
# Rutas Flask
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video_frame")
def video_frame():
    with estado_lock:
        frame = frame_global
    if frame is None:
        return "", 404
    ret, buffer = cv2.imencode(".jpg", frame)
    if not ret:
        return "", 500
    return Response(buffer.tobytes(), mimetype="image/jpeg")


@app.route("/telemetry")
def get_telemetry():
    with estado_lock:
        datos = dict(telemetria_global)
    return jsonify(datos)


@app.route("/emergency_stop", methods=["POST", "GET"])
def emergency_stop():
    with estado_lock:
        dron = dron_global
    if dron is None:
        return jsonify({"ok": False, "error": "Dron no inicializado"}), 503
    ok = dron.emergency_stop("dashboard")
    return jsonify({"ok": ok, "mensaje": "Parada de emergencia enviada"})

@app.route("/clear_failsafe", methods=["POST", "GET"])
def clear_failsafe():
    with estado_lock:
        dron = dron_global
    if dron is None:
        return jsonify({"ok": False, "error": "Dron no inicializado"}), 503
    dron.clear_failsafe()
    return jsonify({"ok": True, "mensaje": "Failsafe limpiado"})


# ---------------------------------------------------------------------------
# Evidencias (imagen + metadatos JSON)
# ---------------------------------------------------------------------------

def guardar_evidencia(frame, telemetria: dict, num_detecciones: int):
    try:
        cv2.imwrite("evidencia_rescate.jpg", frame)
        sidecar = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "num_detecciones": num_detecciones,
            "telemetria": telemetria,
        }
        with open("evidencia_rescate.json", "w", encoding="utf-8") as f:
            json.dump(sidecar, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f"[EVIDENCIA] Error guardando evidencia: {e}")


# ---------------------------------------------------------------------------
# Hilo de captura y visión
# ---------------------------------------------------------------------------

def iniciar_dron(config: Configuracion):
    global frame_global, telemetria_global, dron_global

    def on_failsafe(reason: str):
        print(f"\n🚨 FAILSAFE ACTIVADO: {reason}")

    try:
        dron = ControlDron(on_failsafe=on_failsafe)
    except Exception as e:
        print(f"[DRON] No se pudo inicializar ControlDron: {e}")
        return

    with estado_lock:
        dron_global = dron

    fuente = config.video_fuente
    if fuente.isdigit():
        fuente = int(fuente)

    cap = cv2.VideoCapture(fuente)
    if not cap.isOpened():
        print(f"Error: No se pudo abrir la fuente de video: {config.video_fuente}")
        return

    print("[DRON] Iniciando patrulla con HUD...")
    alerta_enviada = False
    contador_detecciones = 0
    detecciones_validas = []
    t_prev = time.time()
    fps_ema = 0.0

    while True:
        ret, frame = cap.read()
        if not ret:
            if isinstance(fuente, str):
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            else:
                print("[DRON] Cámara sin señal. Reintentando...")
                time.sleep(0.5)
                continue

        frame = cv2.resize(frame, (640, 360))
        altitud = dron.get_altitude()
        telemetria = dron.get_telemetry()

        # Compatibilidad: conservamos claves en español para index.html
        telemetria_compat = {
            **telemetria,
            "altitud": telemetria.get("altitude_m", 0.0),
            "bateria": telemetria.get("battery_pct") or 0.0,
            "modo": telemetria.get("mode", "UNKNOWN"),
        }
        with estado_lock:
            telemetria_global = telemetria_compat

        modo_largo = altitud > config.altitud_modo_largo
        en_failsafe = dron.is_failsafe_active()
        frame_procesado = frame.copy()

        # --- HUD superior izquierdo ---
        ahora = datetime.now()
        fecha_str = ahora.strftime("%Y-%m-%d %H:%M:%S")
        coord_str = "LAT: 23.1136 LON: -82.3666"
        cv2.putText(frame_procesado, fecha_str, (10, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        cv2.putText(frame_procesado, coord_str, (10, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

        # --- HUD superior derecho ---
        bat = telemetria_compat.get("bateria", 0.0)
        bat_str = f"BAT: {bat:.1f}%" if isinstance(bat, (int, float)) else "BAT: N/A"
        alt_str = f"ALT: {altitud:.1f}m"
        cv2.putText(frame_procesado, bat_str, (500, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        cv2.putText(frame_procesado, alt_str, (500, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        if en_failsafe:
            cv2.putText(frame_procesado, "FAILSAFE ACTIVO", (180, 180),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 3)

        # --- Detección ---
        resultados = detectar_personas(frame_procesado,
                                       modo_larga_distancia=modo_largo)

        detecciones_validas = []
        frame_area = frame_procesado.shape[0] * frame_procesado.shape[1]

        if isinstance(resultados, list) and len(resultados) > 0:
            for p in resultados:
                try:
                    x, y, w, h = p["caja"]
                except (KeyError, TypeError, ValueError):
                    continue

                # Filtro de tamaño mínimo para evitar falsos positivos
                if w < 12 or h < 12 or (w * h) < 0.002 * frame_area:
                    continue

                detecciones_validas.append(p)
                cv2.rectangle(frame_procesado, (x, y), (x + w, y + h),
                              (0, 255, 0), 3)
                cv2.putText(frame_procesado, "Persona", (x, max(15, y - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        # --- Validación temporal de detecciones ---
        if len(detecciones_validas) > 0:
            contador_detecciones += 1
        else:
            contador_detecciones = 0

        if contador_detecciones >= config.confirmaciones_deteccion and not en_failsafe:
            if not alerta_enviada:
                print(f"\n🚨 ¡OBJETIVO DETECTADO a {altitud:.1f}m! "
                      f"Guardando evidencia...")
                guardar_evidencia(frame_procesado, telemetria_compat,
                                  len(detecciones_validas))

                dron.hold(reason=f"deteccion confirmada ({len(detecciones_validas)} personas)")
                dron.descend_safe(
                    target_altitude_m=config.altitud_descenso_objetivo,
                    reason="aproximacion a objetivo detectado",
                )
                alerta_enviada = True
        else:
            if alerta_enviada and contador_detecciones == 0:
                print("✅ Zona despejada. Reanudando patrulla.")
                alerta_enviada = False

        # Métricas de rendimiento para el dashboard
        t_now = time.time()
        dt = max(1e-3, t_now - t_prev)
        t_prev = t_now
        fps_inst = 1.0 / dt
        fps_ema = fps_inst if fps_ema == 0.0 else (0.9 * fps_ema + 0.1 * fps_inst)
        telemetria_compat["fps"] = round(fps_ema, 1)
        telemetria_compat["detecciones"] = len(detecciones_validas)
        telemetria_compat["tracker_activo"] = bool(len(detecciones_validas) > 0 or modo_largo)

        with estado_lock:
            telemetria_global = telemetria_compat
            frame_global = frame_procesado

        time.sleep(0.02)


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("SISTEMA NATALY - HUD Y TELEMETRIA ACTIVADOS")
    config = cargar_configuracion("config.json")
    print(f"[CONFIG] umbral={config.umbral_confianza} "
          f"confirmaciones={config.confirmaciones_deteccion} "
          f"fuente={config.video_fuente}")

    hilo_dron = threading.Thread(target=iniciar_dron, args=(config,))
    hilo_dron.daemon = True
    hilo_dron.start()

    try:
        from waitress import serve
        print("[WEB] Sirviendo con Waitress en http://0.0.0.0:5000")
        serve(app, host="0.0.0.0", port=5000, threads=4)
    except ImportError:
        print("[WEB] Waitress no instalado; usando Flask de desarrollo")
        app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
