"""
nataly_vision.py — Visión artificial para NATALY Vision SDK
Mejoras:
- Carga única del modelo TFLite
- Configuración cacheada y validada
- Procesamiento YOLO robusto (formas de salida variables, clamp de cajas)
- Slicing 2x2 optimizado en modo larga distancia + NMS global
- Tracker ligero por IoU (IDs estables)
- Salto de inferencia cuando ya hay objetivo rastreado (más FPS)
"""

import os
import json
import time
import logging
import threading
import cv2
import numpy as np

logger = logging.getLogger("nataly.vision")

# ---------------------------------------------------------------------------
# Carga única del modelo TFLite
# ---------------------------------------------------------------------------

MODEL_PATH = os.getenv("NATALY_MODEL_PATH", "yolov8n.tflite")
NET = None
NET_TERMICO = None
MODELO_TERMICO_PATH = ""


def _cargar_modelo():
    global NET
    if NET is not None:
        return NET
    if not os.path.exists(MODEL_PATH):
        logger.error(f"No se encontró el modelo: {MODEL_PATH}")
        return None
    logger.info(f"Cargando modelo de IA en memoria: {MODEL_PATH}")
    NET = cv2.dnn.readNetFromTFLite(MODEL_PATH)
    return NET


def _cargar_modelo_termico(path: str = ""):
    global NET_TERMICO, MODELO_TERMICO_PATH
    if not path:
        return None
    if NET_TERMICO is not None and MODELO_TERMICO_PATH == path:
        return NET_TERMICO
    if not os.path.exists(path):
        logger.warning(f"Modelo térmico no encontrado: {path}; se usará el modelo RGB")
        return None
    logger.info(f"Cargando modelo térmico en memoria: {path}")
    NET_TERMICO = cv2.dnn.readNetFromTFLite(path)
    MODELO_TERMICO_PATH = path
    return NET_TERMICO


def medir_luz_imagen(image) -> float:
    """Devuelve el brillo medio de la imagen en escala 0..255."""
    if image is None:
        return 0.0
    if image.ndim == 2:
        gray = image
    elif image.shape[2] == 1:
        gray = image[:, :, 0]
    else:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if gray.dtype != np.uint8:
        gray = np.clip(gray, 0, 255).astype(np.uint8)
    return float(gray.mean())


def preprocesar_termica(image, usar_clahe=True, colormap="INFERNO"):
    """Adapta una imagen térmica (gris, 16 bits o color) para visión artificial."""
    if image is None:
        return None
    img = image
    if img.dtype in (np.uint16, np.int16):
        f = img.astype(np.float32)
        mn, mx = float(f.min()), float(f.max())
        if mx > mn:
            img = ((f - mn) / (mx - mn) * 255.0).astype(np.uint8)
        else:
            img = np.zeros(img.shape, dtype=np.uint8)
    elif img.dtype != np.uint8:
        img = np.clip(img, 0, 255).astype(np.uint8)

    if img.ndim == 2:
        gray = img
    elif img.shape[2] == 1:
        gray = img[:, :, 0]
    else:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    if usar_clahe:
        try:
            clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
            gray = clahe.apply(gray)
        except cv2.error:
            pass

    mapa = {
        "INFERNO": cv2.COLORMAP_INFERNO,
        "JET": cv2.COLORMAP_JET,
        "HOT": cv2.COLORMAP_HOT,
        "BONE": cv2.COLORMAP_BONE,
        "TURBO": cv2.COLORMAP_TURBO,
        "GRAY": None,
    }
    code = mapa.get(str(colormap).upper(), cv2.COLORMAP_INFERNO)
    if code is None:
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    return cv2.applyColorMap(gray, code)


# ---------------------------------------------------------------------------
# Configuración cacheada
# ---------------------------------------------------------------------------

_CONFIG_CACHE = None


def cargar_configuracion():
    global _CONFIG_CACHE
    if _CONFIG_CACHE is not None:
        return _CONFIG_CACHE

    defaults = {
        "umbral_confianza": 0.40,
        "camara_id": 0,
        "tiempo_espera_segundos": 3,
        "intervalo_inferencia_con_objetivo": 2,
        "modelo_termico": "",
        "termico_clahe": True,
        "termico_colormap": "INFERNO",
    }
    if not os.path.exists("config.json"):
        _CONFIG_CACHE = defaults
        return _CONFIG_CACHE

    try:
        with open("config.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        cfg = {**defaults, **data}
        cfg["umbral_confianza"] = float(cfg["umbral_confianza"])
        cfg["intervalo_inferencia_con_objetivo"] = max(
            1, int(cfg.get("intervalo_inferencia_con_objetivo", 2))
        )
        _CONFIG_CACHE = cfg
        return cfg
    except (OSError, ValueError, json.JSONDecodeError) as e:
        logger.error(f"Error leyendo config.json: {e}; usando defaults")
        _CONFIG_CACHE = defaults
        return _CONFIG_CACHE


# ---------------------------------------------------------------------------
# Utilidades geométricas y NMS
# ---------------------------------------------------------------------------

def _clampear_caja(caja, width, height):
    x, y, w, h = caja
    x = max(0, min(int(round(x)), max(0, width - 1)))
    y = max(0, min(int(round(y)), max(0, height - 1)))
    w = max(0, min(int(round(w)), width - x))
    h = max(0, min(int(round(h)), height - y))
    return [x, y, w, h]


def _iou(box_a, box_b):
    x_a = max(box_a[0], box_b[0])
    y_a = max(box_a[1], box_b[1])
    x_b = min(box_a[0] + box_a[2], box_b[0] + box_b[2])
    y_b = min(box_a[1] + box_a[3], box_b[1] + box_b[3])
    inter = max(0, x_b - x_a) * max(0, y_b - y_a)
    area_a = max(0, box_a[2]) * max(0, box_a[3])
    area_b = max(0, box_b[2]) * max(0, box_b[3])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _nms_global(detecciones, umbral_conf, iou_threshold=0.45, width=None, height=None):
    if not detecciones:
        return []
    boxes = []
    confs = []
    for d in detecciones:
        caja = d["caja"]
        if width is not None and height is not None:
            caja = _clampear_caja(caja, width, height)
        if caja[2] <= 0 or caja[3] <= 0:
            continue
        boxes.append(caja)
        confs.append(float(d.get("confianza", 0.0)))
    if not boxes:
        return []
    indices = cv2.dnn.NMSBoxes(boxes, confs, float(umbral_conf), float(iou_threshold))
    salida = []
    if len(indices) > 0:
        for i in indices.flatten():
            idx = int(i)
            salida.append({"caja": boxes[idx], "confianza": confs[idx]})
    return salida


# ---------------------------------------------------------------------------
# Procesamiento YOLO sobre una imagen o recorte
# ---------------------------------------------------------------------------

def procesar_imagen_yolo(image, umbral, net=None):
    if net is None:
        net = _cargar_modelo()
    if net is None or image is None:
        return []

    height, width = image.shape[:2]
    if height < 10 or width < 10:
        return []

    blob = cv2.dnn.blobFromImage(
        image, 1.0 / 255.0, (640, 640), swapRB=True, crop=False
    )
    net.setInput(blob)
    outputs = net.forward()
    output = outputs[0]

    # Soporta (1, 84, 8400) y (1, 8400, 84)
    preds = output
    if preds.ndim == 3:
        preds = preds[0]
    if preds.ndim == 2 and preds.shape[0] < preds.shape[1]:
        preds = preds.T

    boxes = []
    confidences = []

    for row in preds:
        if len(row) < 5:
            continue
        scores = row[4:]
        class_id = int(np.argmax(scores))
        confidence = float(scores[class_id])
        if class_id != 0 or confidence < umbral:
            continue

        cx = float(row[0]) * width
        cy = float(row[1]) * height
        bw = float(row[2]) * width
        bh = float(row[3]) * height
        x = cx - bw / 2.0
        y = cy - bh / 2.0
        caja = _clampear_caja([x, y, bw, bh], width, height)
        if caja[2] < 4 or caja[3] < 4:
            continue
        boxes.append(caja)
        confidences.append(confidence)

    return _nms_global(
        [{"caja": b, "confianza": c} for b, c in zip(boxes, confidences)],
        umbral,
        iou_threshold=0.45,
        width=width,
        height=height,
    )


# ---------------------------------------------------------------------------
# Tracker ligero por IoU
# ---------------------------------------------------------------------------

class _IOUTracker:
    def __init__(self, max_missed=10):
        self.max_missed = max_missed
        self.next_id = 1
        self.tracks = {}  # id -> {"caja": [...], "confianza": float, "missed": int}

    def has_tracks(self):
        return len(self.tracks) > 0

    def get_cached(self):
        return [
            {
                "caja": list(t["caja"]),
                "confianza": t["confianza"],
                "id": tid,
            }
            for tid, t in self.tracks.items()
        ]

    def update(self, detecciones):
        if not detecciones:
            for tid in list(self.tracks.keys()):
                self.tracks[tid]["missed"] += 1
                if self.tracks[tid]["missed"] > self.max_missed:
                    del self.tracks[tid]
            return []

        pairs = []
        track_ids = list(self.tracks.keys())
        for det_idx, det in enumerate(detecciones):
            for tid in track_ids:
                iou = _iou(det["caja"], self.tracks[tid]["caja"])
                if iou >= 0.35:
                    pairs.append((iou, det_idx, tid))
        pairs.sort(reverse=True, key=lambda p: p[0])

        matched_dets = set()
        matched_tracks = set()
        for _, det_idx, tid in pairs:
            if det_idx in matched_dets or tid in matched_tracks:
                continue
            matched_dets.add(det_idx)
            matched_tracks.add(tid)
            det = detecciones[det_idx]
            self.tracks[tid] = {
                "caja": list(det["caja"]),
                "confianza": float(det.get("confianza", 0.0)),
                "missed": 0,
            }

        for tid in list(self.tracks.keys()):
            if tid not in matched_tracks:
                self.tracks[tid]["missed"] += 1
                if self.tracks[tid]["missed"] > self.max_missed:
                    del self.tracks[tid]

        for det_idx, det in enumerate(detecciones):
            if det_idx in matched_dets:
                continue
            tid = self.next_id
            self.next_id += 1
            self.tracks[tid] = {
                "caja": list(det["caja"]),
                "confianza": float(det.get("confianza", 0.0)),
                "missed": 0,
            }

        return [
            {
                "caja": list(t["caja"]),
                "confianza": t["confianza"],
                "id": tid,
            }
            for tid, t in self.tracks.items()
            if t["missed"] == 0
        ]


_TRACKER = _IOUTracker(max_missed=10)
_TRACKER_LOCK = threading.Lock()
_FRAME_COUNTER = 0
_LAST_SHAPE = None


def reiniciar_tracker():
    """Reinicia el estado interno del tracker (útil para benchmarks y tests)."""
    global _FRAME_COUNTER, _LAST_SHAPE
    with _TRACKER_LOCK:
        _TRACKER.tracks.clear()
        _FRAME_COUNTER = 0
        _LAST_SHAPE = None


# ---------------------------------------------------------------------------
# Recortes para modo larga distancia
# ---------------------------------------------------------------------------

def _generar_recortes(width, height):
    w1 = int(width * 0.6)
    h1 = int(height * 0.6)
    x2 = int(width * 0.4)
    y2 = int(height * 0.4)
    return [
        (0, 0, w1, h1),
        (x2, 0, width, h1),
        (0, y2, w1, height),
        (x2, y2, width, height),
    ]


# ---------------------------------------------------------------------------
# API principal
# ---------------------------------------------------------------------------

def detectar_personas(
    imagen_entrada,
    umbral_confianza=None,
    modo_larga_distancia=True,
    altitud=None,
    usar_tracker=True,
    modo_termico=False,
):
    global _FRAME_COUNTER, _LAST_SHAPE

    config = cargar_configuracion()
    if umbral_confianza is None:
        umbral_confianza = config.get("umbral_confianza", 0.40)
    umbral_confianza = float(umbral_confianza)

    if isinstance(imagen_entrada, str):
        image = cv2.imread(imagen_entrada)
    else:
        image = imagen_entrada

    if image is None:
        logger.error("No se pudo leer la imagen de entrada.")
        return []

    height, width = image.shape[:2]
    if height < 10 or width < 10:
        return []

    net_sel = _cargar_modelo()
    if modo_termico:
        image = preprocesar_termica(
            image,
            usar_clahe=bool(config.get("termico_clahe", True)),
            colormap=str(config.get("termico_colormap", "INFERNO")),
        )
        net_t = _cargar_modelo_termico(str(config.get("modelo_termico", "")))
        if net_t is not None:
            net_sel = net_t

    with _TRACKER_LOCK:
        _FRAME_COUNTER += 1
        frame_idx = _FRAME_COUNTER

        # Si cambia la resolución, reiniciamos el tracker
        if _LAST_SHAPE != (height, width):
            _TRACKER.tracks.clear()
            _LAST_SHAPE = (height, width)

        intervalo = max(1, int(config.get("intervalo_inferencia_con_objetivo", 2)))
        if usar_tracker and _TRACKER.has_tracks() and intervalo > 1 and (frame_idx % intervalo != 0):
            return _TRACKER.get_cached()

    # --- Ejecutar inferencia real ---
    detecciones = []

    if modo_larga_distancia:
        kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
        try:
            image_enhanced = cv2.filter2D(
                image, -1, kernel, borderType=cv2.BORDER_REPLICATE
            )
        except cv2.error:
            image_enhanced = image

        recortes = _generar_recortes(width, height)
        for (x1, y1, x2, y2) in recortes:
            if x2 <= x1 or y2 <= y1:
                continue
            recorte = image_enhanced[y1:y2, x1:x2]
            res = procesar_imagen_yolo(recorte, umbral_confianza, net=net_sel)
            for p in res:
                caja = p["caja"]
                caja[0] += x1
                caja[1] += y1
                detecciones.append(
                    {"caja": caja, "confianza": p.get("confianza", 0.0)}
                )

        detecciones = _nms_global(
            detecciones,
            umbral_confianza,
            iou_threshold=0.45,
            width=width,
            height=height,
        )
    else:
        detecciones = procesar_imagen_yolo(image, umbral_confianza, net=net_sel)

    if not usar_tracker:
        return detecciones

    with _TRACKER_LOCK:
        resultado_final = _TRACKER.update(detecciones)

    return resultado_final
