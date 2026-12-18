"""
control_mavlink.py — Control seguro del dron vía MAVLink
NATALY Vision SDK · Fase 1: Seguridad y fiabilidad
"""

import os
import json
import time
import logging
import threading
from dataclasses import dataclass
from typing import Optional, Callable
from datetime import datetime, timezone
from enum import Enum

try:
    from pymavlink import mavutil
    MAVLINK_AVAILABLE = True
except ImportError:
    MAVLINK_AVAILABLE = False

logger = logging.getLogger("nataly.control")


class FlightMode(Enum):
    GUIDED = "GUIDED"
    LOITER = "LOITER"
    RTL = "RTL"
    LAND = "LAND"


@dataclass
class SafetyLimits:
    max_altitude_m: float = 120.0
    min_altitude_m: float = 1.0
    max_descent_speed_ms: float = 1.5
    max_ascent_speed_ms: float = 2.0
    max_distance_from_home_m: float = 500.0
    heartbeat_timeout_s: float = 3.0
    command_timeout_s: float = 1.0


@dataclass
class CommandRecord:
    timestamp: str
    command: str
    args: dict
    reason: str
    altitude_m: float
    detection: Optional[dict] = None
    ack_received: bool = False
    latency_ms: Optional[float] = None


class AuditLog:
    def __init__(self, path: str = "audit_log.jsonl"):
        self.path = path
        self._lock = threading.Lock()

    def record(self, rec: CommandRecord):
        with self._lock:
            try:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec.__dict__, ensure_ascii=False) + "\n")
            except OSError as e:
                logger.error(f"No se pudo escribir audit log: {e}")


class ControlDron:
    def __init__(
        self,
        connection_string: Optional[str] = None,
        simulation: Optional[bool] = None,
        limits: Optional[SafetyLimits] = None,
        audit: Optional[AuditLog] = None,
        on_failsafe: Optional[Callable[[str], None]] = None,
    ):
        if simulation is None:
            simulation = os.getenv("SIMULATION_MODE", "false").lower() in ("1", "true", "yes")
        self.simulation = bool(simulation)

        self.limits = limits or SafetyLimits()
        self.audit = audit or AuditLog()
        self.on_failsafe = on_failsafe

        self._conn = None
        self._last_heartbeat = 0.0
        self._heartbeat_lock = threading.Lock()
        self._watchdog_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._failsafe_active = False
        self._cmd_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._last_altitude_m = 0.0
        self._acks = {}

        if self.simulation:
            logger.warning("ControlDron en MODO SIMULACIÓN (SIMULATION_MODE=true)")
        else:
            if not MAVLINK_AVAILABLE:
                raise RuntimeError(
                    "pymavlink no está instalado. Instálalo o activa SIMULATION_MODE=true"
                )
            self._connect(connection_string or "udp:127.0.0.1:14550")

        self._start_watchdog()

    def _connect(self, connection_string: str):
        logger.info(f"Conectando a MAVLink en {connection_string}...")
        self._conn = mavutil.mavlink_connection(connection_string)
        self._conn.wait_heartbeat(timeout=10)
        self._mark_heartbeat()
        logger.info("Heartbeat inicial recibido. Conexión MAVLink establecida.")

    def _mark_heartbeat(self):
        with self._heartbeat_lock:
            self._last_heartbeat = time.monotonic()

    def _start_watchdog(self):
        self._watchdog_thread = threading.Thread(
            target=self._watchdog_loop, name="mavlink-watchdog", daemon=True
        )
        self._watchdog_thread.start()

    def _watchdog_loop(self):
        while not self._stop_event.is_set():
            if self.simulation:
                time.sleep(0.5)
                continue
            try:
                # Leemos todos los mensajes sin filtrar para no descartar ninguno
                while True:
                    msg = self._conn.recv_match(blocking=False)
                    if not msg:
                        break
                    mtype = msg.get_type()
                    if mtype == "HEARTBEAT":
                        self._mark_heartbeat()
                    elif mtype == "GLOBAL_POSITION_INT":
                        with self._state_lock:
                            self._last_altitude_m = msg.relative_alt / 1000.0
                    elif mtype == "COMMAND_ACK":
                        with self._state_lock:
                            self._acks[msg.command] = (
                                msg.result == mavutil.mavlink.MAV_RESULT_ACCEPTED
                            )
            except Exception as e:
                logger.error(f"Error leyendo MAVLink: {e}")

            with self._heartbeat_lock:
                elapsed = time.monotonic() - self._last_heartbeat
            if elapsed > self.limits.heartbeat_timeout_s and not self._failsafe_active:
                self._trigger_failsafe(f"heartbeat perdido ({elapsed:.1f}s)")
            time.sleep(0.1)

    def _trigger_failsafe(self, reason: str):
        self._failsafe_active = True
        logger.critical(f"FAILSAFE ACTIVADO: {reason}")
        try:
            self._send_mode(FlightMode.RTL, reason=f"failsafe: {reason}", bypass_failsafe=True)
        except Exception as e:
            logger.error(f"No se pudo enviar RTL en failsafe: {e}")
        if self.on_failsafe:
            try:
                self.on_failsafe(reason)
            except Exception as e:
                logger.error(f"Callback failsafe falló: {e}")

    def is_failsafe_active(self) -> bool:
        return self._failsafe_active

    def clear_failsafe(self):
        self._failsafe_active = False
        logger.info("Failsafe limpiado manualmente.")

    def _send_mode(self, mode: FlightMode, reason: str = "",
                   bypass_failsafe: bool = False) -> bool:
        if self._failsafe_active and not bypass_failsafe:
            logger.warning(f"Comando {mode.value} rechazado: failsafe activo")
            return False
        if self.simulation:
            logger.info(f"[SIM] Cambio de modo -> {mode.value} ({reason})")
            self._audit(mode.value, {}, reason)
            return True
        with self._cmd_lock:
            t0 = time.monotonic()
            self._conn.mav.set_mode_send(
                self._conn.target_system,
                mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
                self._mode_to_ardupilot(mode),
            )
            ack = self._wait_ack(mavutil.mavlink.MAV_CMD_DO_SET_MODE,
                                 timeout=self.limits.command_timeout_s)
            latency = (time.monotonic() - t0) * 1000
            self._audit(mode.value, {}, reason, ack, latency)
            return ack

    def _mode_to_ardupilot(self, mode: FlightMode) -> int:
        return {
            FlightMode.GUIDED: 4,
            FlightMode.LOITER: 5,
            FlightMode.RTL: 6,
            FlightMode.LAND: 9,
        }.get(mode, 4)

    def _wait_ack(self, command: int, timeout: float = 1.0) -> bool:
        deadline = time.monotonic() + timeout
        with self._state_lock:
            self._acks.pop(command, None)
        while time.monotonic() < deadline:
            with self._state_lock:
                if command in self._acks:
                    return self._acks.pop(command)
            time.sleep(0.05)
        return False

    def _audit(self, command: str, args: dict, reason: str,
               ack: bool = False, latency_ms: Optional[float] = None,
               detection: Optional[dict] = None):
        rec = CommandRecord(
            timestamp=datetime.now(timezone.utc).isoformat(),
            command=command,
            args=args,
            reason=reason,
            altitude_m=self.get_altitude(),
            detection=detection,
            ack_received=ack,
            latency_ms=latency_ms,
        )
        self.audit.record(rec)

    def get_altitude(self) -> float:
        if self.simulation:
            return 10.0
        with self._state_lock:
            return self._last_altitude_m

    def get_telemetry(self) -> dict:
        if self.simulation:
            return {
                "altitude_m": 10.0,
                "battery_pct": 85,
                "heading_deg": 0,
                "mode": "GUIDED",
                "failsafe": self._failsafe_active,
            }
        return {
            "altitude_m": self.get_altitude(),
            "battery_pct": None,
            "heading_deg": None,
            "mode": None,
            "failsafe": self._failsafe_active,
        }

    def hold(self, reason: str = "") -> bool:
        return self._send_mode(FlightMode.LOITER, reason=reason)

    def rtl(self, reason: str = "") -> bool:
        return self._send_mode(FlightMode.RTL, reason=reason)

    def land(self, reason: str = "") -> bool:
        return self._send_mode(FlightMode.LAND, reason=reason)

    def descend_safe(self, target_altitude_m: float, reason: str = "") -> bool:
        if target_altitude_m < self.limits.min_altitude_m:
            logger.error(
                f"Descenso rechazado: altitud objetivo {target_altitude_m}m "
                f"< mínima {self.limits.min_altitude_m}m"
            )
            return False
        current = self.get_altitude()
        if current - target_altitude_m > 50.0:
            logger.error("Descenso rechazado: diferencia > 50m (probable error de altitud)")
            return False
        if self.simulation:
            logger.info(f"[SIM] Descenso a {target_altitude_m}m ({reason})")
            self._audit("DESCEND", {"target_m": target_altitude_m}, reason)
            return True
        with self._cmd_lock:
            t0 = time.monotonic()
            self._conn.mav.command_long_send(
                self._conn.target_system,
                self._conn.target_component,
                mavutil.mavlink.MAV_CMD_DO_CHANGE_ALTITUDE,
                0,
                target_altitude_m,
                mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT,
                0, 0, 0, 0, 0,
            )
            ack = self._wait_ack(mavutil.mavlink.MAV_CMD_DO_CHANGE_ALTITUDE,
                                 timeout=self.limits.command_timeout_s)
            latency = (time.monotonic() - t0) * 1000
            self._audit("DESCEND", {"target_m": target_altitude_m}, reason, ack, latency)
            return ack

    def emergency_stop(self, reason: str = "manual") -> bool:
        logger.warning(f"PARADA DE EMERGENCIA: {reason}")
        self._failsafe_active = True
        try:
            self._send_mode(FlightMode.LOITER, reason=f"emergency: {reason}",
                            bypass_failsafe=True)
        except Exception as e:
            logger.error(f"Parada de emergencia falló: {e}")
        return True

    def close(self):
        self._stop_event.set()
        if self._watchdog_thread:
            self._watchdog_thread.join(timeout=2)
        if self._conn:
            self._conn.close()
