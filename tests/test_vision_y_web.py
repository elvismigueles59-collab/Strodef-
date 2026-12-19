import os
import unittest

os.environ["SIMULATION_MODE"] = "true"

from control_mavlink import ControlDron, AuditLog
import nataly_vision as nv
import main as main_mod


class TestVisionUtilidades(unittest.TestCase):
    def test_clampear_caja_limita_bordes(self):
        caja = nv._clampear_caja([-5, -10, 700, 400], 640, 360)
        self.assertEqual(caja[0], 0)
        self.assertEqual(caja[1], 0)
        self.assertLessEqual(caja[0] + caja[2], 640)
        self.assertLessEqual(caja[1] + caja[3], 360)

    def test_nms_elimina_cajas_duplicadas(self):
        dets = [
            {"caja": [10, 10, 50, 50], "confianza": 0.9},
            {"caja": [12, 12, 50, 50], "confianza": 0.8},
        ]
        res = nv._nms_global(dets, 0.4, iou_threshold=0.45, width=640, height=360)
        self.assertEqual(len(res), 1)
        self.assertGreaterEqual(res[0]["confianza"], 0.8)

    def test_nms_conserva_cajas_lejanas(self):
        dets = [
            {"caja": [10, 10, 40, 40], "confianza": 0.9},
            {"caja": [300, 200, 40, 40], "confianza": 0.85},
        ]
        res = nv._nms_global(dets, 0.4, iou_threshold=0.45, width=640, height=360)
        self.assertEqual(len(res), 2)

    def test_tracker_iou_mantiene_id_estable(self):
        tracker = nv._IOUTracker(max_missed=5)
        r1 = tracker.update([{"caja": [10, 10, 50, 50], "confianza": 0.9}])
        self.assertEqual(len(r1), 1)
        tid1 = r1[0]["id"]
        r2 = tracker.update([{"caja": [12, 12, 50, 50], "confianza": 0.88}])
        self.assertEqual(len(r2), 1)
        self.assertEqual(r2[0]["id"], tid1)

    def test_generar_recortes_validos(self):
        recortes = nv._generar_recortes(640, 360)
        self.assertEqual(len(recortes), 4)
        for x1, y1, x2, y2 in recortes:
            self.assertGreaterEqual(x1, 0)
            self.assertGreaterEqual(y1, 0)
            self.assertLessEqual(x2, 640)
            self.assertLessEqual(y2, 360)
            self.assertGreater(x2, x1)
            self.assertGreater(y2, y1)

    def test_cargar_configuracion_cacheada(self):
        c1 = nv.cargar_configuracion()
        c2 = nv.cargar_configuracion()
        self.assertIs(c1, c2)
        self.assertIn("umbral_confianza", c1)


class TestWebEndpoints(unittest.TestCase):
    def setUp(self):
        self.dron = ControlDron(simulation=True, audit=AuditLog("/dev/null"))
        main_mod.dron_global = self.dron
        main_mod.telemetria_global = {"altitud": 10.0, "bateria": 85}
        self.client = main_mod.app.test_client()

    def tearDown(self):
        main_mod.dron_global = None
        self.dron.close()

    def test_endpoint_telemetry(self):
        resp = self.client.get("/telemetry")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIsInstance(data, dict)
        self.assertIn("altitud", data)

    def test_endpoint_emergency_stop_y_clear(self):
        r1 = self.client.post("/emergency_stop")
        self.assertEqual(r1.status_code, 200)
        self.assertTrue(r1.get_json()["ok"])
        self.assertTrue(self.dron.is_failsafe_active())

        r2 = self.client.post("/clear_failsafe")
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.get_json()["ok"])
        self.assertFalse(self.dron.is_failsafe_active())


if __name__ == "__main__":
    unittest.main()
