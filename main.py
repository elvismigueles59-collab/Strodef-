import cv2
import time
import threading
from flask import Flask, render_template, Response
from nataly_vision import detectar_personas
from control_mavlink import ControlDron

app = Flask(__name__)
frame_global = None 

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

def iniciar_dron():
    global frame_global
    dron = ControlDron()
    
    cap = cv2.VideoCapture("people-detection.mp4")
    if not cap.isOpened():
        print("Error: No se pudo abrir el video.")
        return

    print("[DRON] Iniciando patrulla. Modo Diurno (Sin filtro térmico).")
    alerta_enviada = False

    while True:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            continue

        frame = cv2.resize(frame, (640, 360))
        
        altitud_actual = dron.obtener_altitud()
        
        # Lógica: Si está a más de 12m, usa Slicing. Si está abajo, modo normal.
        if altitud_actual > 12.0:
            modo_largo = True
        else:
            modo_largo = False

        # --- MODO DIURNO (RGB, sin filtro térmico) ---
        frame_procesado = frame.copy()

        resultados = detectar_personas(frame_procesado, modo_larga_distancia=modo_largo)

        if isinstance(resultados, list) and len(resultados) > 0:
            for p in resultados:
                x, y, w, h = p['caja']
                cv2.rectangle(frame_procesado, (x, y), (x + w, y + h), (0, 255, 0), 3)
                cv2.putText(frame_procesado, "Persona", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

            if not alerta_enviada:
                print(f"\n🚨 ¡OBJETIVO DETECTADO a {altitud_actual}m! Enviando comandos...")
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
    print("=====================================================")
    print("   SISTEMA NATALY - MODO DIURNO Y ALTITUD INTELIGENTE")
    print("=====================================================")
    
    hilo_dron = threading.Thread(target=iniciar_dron)
    hilo_dron.daemon = True
    hilo_dron.start()

    print("✅ Servidor web listo en: http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
