"""
mock_pixhawk.py — Simulador Pixhawk por MAVLink real (UDP)
Envía heartbeats durante los primeros 4 segundos y luego se calla
para comprobar que el watchdog de ControlDron activa RTL por sí solo.
"""

import os
import time
import signal
from pymavlink import mavutil

CONN_STR = "udpout:127.0.0.1:14550"
STOP_AFTER_S = float(os.getenv("MOCK_STOP_AFTER", "4.0"))

print(f"[MOCK PIXHAWK] Iniciando simulador MAVLink -> {CONN_STR}")
print(f"[MOCK PIXHAWK] Enviará heartbeats durante {STOP_AFTER_S:.1f}s y luego se callará")
print("[MOCK PIXHAWK] (seguirá escuchando para mostrar comandos entrantes)")

conn = mavutil.mavlink_connection(CONN_STR)
altitud_m = 15.0
modo_actual = 4  # GUIDED
running = True
t_inicio = time.time()


def detener(sig, frame):
    global running
    running = False
    print("\n[MOCK PIXHAWK] Deteniendo simulador...")


signal.signal(signal.SIGINT, detener)

while running and (time.time() - t_inicio) < 12.0:
    enviando = (time.time() - t_inicio) < STOP_AFTER_S

    if enviando:
        conn.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_QUADROTOR,
            mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED
            | mavutil.mavlink.MAV_MODE_FLAG_STABILIZE_ENABLED,
            modo_actual,
            mavutil.mavlink.MAV_STATE_ACTIVE,
        )
        alt_mm = int(altitud_m * 1000)
        conn.mav.global_position_int_send(
            0, 0, 0, alt_mm, alt_mm, 0, 0, 0, 0
        )

    # Escuchar comandos entrantes
    deadline = time.time() + 0.5
    while time.time() < deadline and running:
        msg = conn.recv_match(blocking=True, timeout=0.1)
        if not msg:
            continue
        mtype = msg.get_type()
        if mtype == "SET_MODE":
            modo_actual = msg.custom_mode
            nombre = {4: "GUIDED", 5: "LOITER/HOLD", 6: "RTL", 9: "LAND"}.get(
                modo_actual, str(modo_actual)
            )
            print(f"[MOCK PIXHAWK] SET_MODE recibido -> {modo_actual} ({nombre})")
            if enviando:
                conn.mav.command_ack_send(
                    mavutil.mavlink.MAV_CMD_DO_SET_MODE,
                    mavutil.mavlink.MAV_RESULT_ACCEPTED,
                )
        elif mtype == "COMMAND_LONG":
            print(f"[MOCK PIXHAWK] COMMAND_LONG recibido -> cmd={msg.command}, param1={msg.param1}")
            if msg.command == mavutil.mavlink.MAV_CMD_DO_CHANGE_ALTITUDE:
                altitud_m = float(msg.param1)
                print(f"[MOCK PIXHAWK] Altitud simulada cambiada a {altitud_m:.1f} m")
            if enviando:
                conn.mav.command_ack_send(
                    msg.command,
                    mavutil.mavlink.MAV_RESULT_ACCEPTED,
                )

    if not enviando and int(time.time() - t_inicio) == int(STOP_AFTER_S) + 1:
        print("[MOCK PIXHAWK] Heartbeats detenidos. Esperando reacción del watchdog...")
    time.sleep(0.1)

conn.close()
print("[MOCK PIXHAWK] Simulador cerrado.")
