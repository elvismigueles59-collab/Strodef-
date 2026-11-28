from pymavlink import mavutil
import time

class ControlDron:
    def __init__(self, conexion="udpout:127.0.0.1:14550"):
        print(f"[MAVLINK] Iniciando conexión...")
        self.conectado = False
        self.altitud_actual = 50.0 # El dron inicia a 50 metros
        try:
            self.master = mavutil.mavlink_connection(conexion)
            self.master.wait_heartbeat(timeout=2)
            print("[MAVLINK] ¡Conexión establecida!")
            self.conectado = True
        except Exception as e:
            print("[MAVLINK] AVISO: MODO SIMULACIÓN.")
            self.conectado = False

    def obtener_altitud(self):
        return self.altitud_actual

    def enviar_comando_hold(self):
        if not self.conectado:
            print("   -> [SIMULADO] MAV_CMD: HOLD")
            return
        self.master.mav.set_mode_send(
            self.master.target_system,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            5)
        print("   -> [REAL] MAVLink: Modo LOITER (HOLD)")

    def enviar_comando_descenso(self, altitud=15):
        if not self.conectado:
            print(f"   -> [SIMULADO] MAV_CMD: DESCENDER a {altitud}m")
            self.altitud_actual = altitud
            return
            
        self.master.mav.command_long_send(
            self.master.target_system,
            self.master.target_component,
            mavutil.mavlink.MAV_CMD_NAV_WAYPOINT,
            0, 0, 0, 0, 0, 0, 0, altitud)
        print(f"   -> [REAL] MAVLink: Descender a {altitud}m")
        self.altitud_actual = altitud
