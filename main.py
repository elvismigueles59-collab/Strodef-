import cv2
import time
import threading
from datetime import datetime
from flask import Flask, render_template, Response, jsonify
from nataly_vision import detectar_personas
from control_mavlink import ControlDron

app = Flask(__name__)
frame_global = None 
telemetria_global = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_frame')
def video_frame():
    global frame_global
    if frame_global is not None:
        ret, buffer = cv2.imencode('.jpg', frame_global)
        if ret:
            return Response(buffer.tobytes(), mimetype='image/jpeg')
    return "", 404

@app.route('/telemetry')
def get_telemetry():
    return jsonify(telemetria_global)

def iniciar_dron():
    global frame_global, telemetria_global
    dron = ControlDron()
    
    cap = cv2.VideoCapture("people-detection.mp4")
    if not cap.isOpened():
        print("Error: No se pudo abrir el video.")
        return

    print("[DRON] Iniciando patrulla con HUD...")
    alerta_enviada = False

    while True:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            continue

        frame = cv2.resize(frame, (640, 360))
        
        altitud = dron.obtener_altitud()
        telemetria_global = dron.obtener_telemetria()
        
        modo_largo = altitud > 12.0
        frame_procesado = frame.copy()

        # --- DIBUJAR EL HUD (Información en pantalla) ---
        ahora = datetime.now()
        fecha_str = ahora.strftime("%Y-%m-%d %H:%M:%S")
        coord_str = "LAT: 23.1136 LON: -82.3666" # Coordenadas simuladas de La Habana
        
        # Texto superior izquierdo (Fecha y Coordenadas)
        cv2.putText(frame_procesado, fecha_str, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        cv2.putText(frame_procesado, coord_str, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        
        # Texto superior derecho (Altitud y Batería)
        bat_str = f"BAT: {telemetria_global['bateria']:.1f}%"
        alt_str = f"ALT: {telemetria_global['altitud']}m"
        cv2.putText(frame_procesado, bat_str, (500, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        cv2.putText(frame_procesado, alt_str, (500, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        # Analizamos
        resultados = detectar_personas(frame_procesado, modo_larga_distancia=modo_largo)

        if isinstance(resultados, list) and len(resultados) > 0:
            for p in resultados:
                x, y, w, h = p['caja']
                cv2.rectangle(frame_procesado, (x, y), (x + w, y + h), (0, 255, 0), 3)
                cv2.putText(frame_procesado, "Persona", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

            if not alerta_enviada:
                print(f"\n🚨 ¡OBJETIVO DETECTADO a {altitud}m! Guardando evidencia...")
                # GUARDAR EVIDENCIA CON EL HUD (Fecha y Coordenadas)
                cv2.imwrite("evidencia_rescate.jpg", frame_procesado)
                
                dron.enviar_comando_hold()
                dron.enviar_comando_descenso(altitud=10)
                alerta_enviada = True
        else:
            if alerta_enviada:
                print("✅ Zona despejada. Reanudando patrulla.")
                alerta_enviada = False

        frame_global = frame_procesado
        time.sleep(0.02) 

if __name__ == '__main__':
    print("SISTEMA NATALY - HUD Y TELEMETRIA ACTIVADOS")
    hilo_dron = threading.Thread(target=iniciar_dron)
    hilo_dron.daemon = True
    hilo_dron.start()

    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
