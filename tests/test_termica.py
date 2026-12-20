import os
import unittest
import numpy as np
import cv2

os.environ["SIMULATION_MODE"] = "true"

import nataly_vision as nv
import main as main_mod


class TestTermica(unittest.TestCase):
    def test_medir_luz_oscura_y_clara(self):
        oscura = np.zeros((20, 20, 3), dtype=np.uint8)
        clara = np.full((20, 20, 3), 255, dtype=np.uint8)
        self.assertLess(nv.medir_luz_imagen(oscura), 5.0)
        self.assertGreater(nv.medir_luz_imagen(clara), 250.0)

    def test_preprocesar_termica_gris_a_3_canales(self):
        gris = np.full((40, 40), 100, dtype=np.uint8)
        out = nv.preprocesar_termica(gris, usar_clahe=True, colormap="INFERNO")
        self.assertEqual(out.shape, (40, 40, 3))
        self.assertEqual(out.dtype, np.uint8)

    def test_preprocesar_termica_16bit(self):
        img16 = np.linspace(0, 1000, 400).reshape(20, 20).astype(np.uint16)
        out = nv.preprocesar_termica(img16, usar_clahe=True, colormap="JET")
        self.assertEqual(out.shape, (20, 20, 3))
        self.assertEqual(out.dtype, np.uint8)

    def test_preprocesar_termica_imagen_real(self):
        if not os.path.exists("termica_raw.jpg"):
            self.skipTest("termica_raw.jpg no está en la carpeta")
        img = cv2.imread("termica_raw.jpg")
        self.assertIsNotNone(img)
        out = nv.preprocesar_termica(img)
        self.assertEqual(out.shape[2], 3)
        self.assertEqual(out.shape[:2], img.shape[:2])

    def test_decidir_modo_termico_auto_entra_y_sale(self):
        activo = False
        cb = 0
        ca = 0
        for _ in range(3):
            activo, cb, ca, cambio = main_mod.decidir_modo_termico(
                "auto", activo, 30.0, 55.0, 85.0, 3, cb, ca
            )
        self.assertTrue(activo)

        for _ in range(3):
            activo, cb, ca, cambio = main_mod.decidir_modo_termico(
                "auto", activo, 120.0, 55.0, 85.0, 3, cb, ca
            )
        self.assertFalse(activo)

    def test_configuracion_termica_defaults(self):
        cfg = main_mod.Configuracion()
        self.assertIn(cfg.modo_termico, ("auto", "on", "off"))
        self.assertGreaterEqual(cfg.umbral_luz_salir_termica, cfg.umbral_luz_termica)
        self.assertGreaterEqual(cfg.frames_confirmacion_termica, 1)

    def test_detectar_personas_modo_termico_sin_error(self):
        # Imagen sintética gris simulando entrada térmica 640x360
        gris = np.full((360, 640), 60, dtype=np.uint8)
        res = nv.detectar_personas(gris, modo_termico=True, usar_tracker=False)
        self.assertIsInstance(res, list)


if __name__ == "__main__":
    unittest.main()
