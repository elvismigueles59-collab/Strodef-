import os
import unittest

# Forzamos modo simulación para no necesitar dron real ni cámara
os.environ["SIMULATION_MODE"] = "true"

from control_mavlink import ControlDron, SafetyLimits
from main import cargar_configuracion, Configuracion


class TestControlDronSeguridad(unittest.TestCase):
    def setUp(self):
        self.dron = ControlDron(simulation=True)

    def tearDown(self):
        self.dron.close()

    def test_hold_devuelve_true_en_simulacion(self):
        self.assertTrue(self.dron.hold("test hold"))

    def test_descenso_rechaza_bajo_minimo(self):
        self.assertFalse(self.dron.descend_safe(0.5, "bajo minimo"))

    def test_descenso_acepta_valor_valido(self):
        self.assertTrue(self.dron.descend_safe(5.0, "valido"))

    def test_emergency_stop_activa_failsafe(self):
        self.assertFalse(self.dron.is_failsafe_active())
        self.dron.emergency_stop("test")
        self.assertTrue(self.dron.is_failsafe_active())

    def test_failsafe_bloquea_comandos(self):
        self.dron.emergency_stop("test")
        self.assertFalse(self.dron.hold("bloqueado"))

    def test_clear_failsafe_permite_comandos(self):
        self.dron.emergency_stop("test")
        self.dron.clear_failsafe()
        self.assertFalse(self.dron.is_failsafe_active())
        self.assertTrue(self.dron.hold("permitido"))

    def test_limites_personalizados(self):
        limites = SafetyLimits(min_altitude_m=5.0)
        dron = ControlDron(simulation=True, limits=limites)
        try:
            self.assertFalse(dron.descend_safe(3.0, "bajo 5m"))
            self.assertTrue(dron.descend_safe(6.0, "sobre 5m"))
        finally:
            dron.close()


class TestConfiguracion(unittest.TestCase):
    def test_defaults_validos(self):
        cfg = Configuracion()
        self.assertTrue(0.0 <= cfg.umbral_confianza <= 1.0)
        self.assertGreaterEqual(cfg.confirmaciones_deteccion, 1)
        self.assertGreaterEqual(cfg.altitud_descenso_objetivo, 1.0)

    def test_cargar_config_json(self):
        cfg = cargar_configuracion("config.json")
        self.assertIsInstance(cfg, Configuracion)
        self.assertTrue(0.0 <= cfg.umbral_confianza <= 1.0)


if __name__ == "__main__":
    unittest.main()
