"""
benchmark.py — Pruebas de rendimiento y estrés de NATALY Vision SDK
Mide inferencia pura (sin tracker), modo larga distancia (slicing),
rendimiento efectivo con tracker IoU y procesamiento de video real.
"""

import os
import sys
import json
import time
import platform
import cv2
import numpy as np

from nataly_vision import (
    detectar_personas,
    cargar_configuracion,
    reiniciar_tracker,
)


def medir_inferencia_pura(imagen, iteraciones, modo_larga_distancia):
    # Calentamiento (la primera inferencia siempre es más lenta)
    reiniciar_tracker()
    detectar_personas(
        imagen,
        modo_larga_distancia=modo_larga_distancia,
        altitud=15.0 if modo_larga_distancia else 5.0,
        usar_tracker=False,
    )

    t0 = time.perf_counter()
    detecciones_promedio = 0
    for _ in range(iteraciones):
        res = detectar_personas(
            imagen,
            modo_larga_distancia=modo_larga_distancia,
            altitud=15.0 if modo_larga_distancia else 5.0,
            usar_tracker=False,
        )
        if isinstance(res, list):
            detecciones_promedio += len(res)
    t1 = time.perf_counter()

    total = t1 - t0
    promedio = total / iteraciones
    fps = 1.0 / promedio if promedio > 0 else 0.0
    return {
        "iteraciones": iteraciones,
        "tiempo_total_s": round(total, 4),
        "tiempo_promedio_ms": round(promedio * 1000.0, 2),
        "fps": round(fps, 2),
        "detecciones_promedio": round(detecciones_promedio / iteraciones, 2),
    }


def medir_con_tracker(imagen, fotogramas):
    reiniciar_tracker()
    t0 = time.perf_counter()
    for i in range(fotogramas):
        detectar_personas(
            imagen,
            modo_larga_distancia=False,
            altitud=5.0,
            usar_tracker=True,
        )
    t1 = time.perf_counter()
    total = t1 - t0
    promedio = total / fotogramas
    fps = 1.0 / promedio if promedio > 0 else 0.0
    return {
        "fotogramas": fotogramas,
        "tiempo_total_s": round(total, 4),
        "tiempo_promedio_ms": round(promedio * 1000.0, 2),
        "fps_efectivo": round(fps, 2),
    }


def medir_video(video_path, max_frames=30):
    if not os.path.exists(video_path):
        return {"error": f"No existe {video_path}"}

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return {"error": f"No se pudo abrir {video_path}"}

    reiniciar_tracker()
    frames_procesados = 0
    t0 = time.perf_counter()

    while frames_procesados < max_frames:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.resize(frame, (640, 360))
        detectar_personas(
            frame,
            modo_larga_distancia=False,
            altitud=10.0,
            usar_tracker=True,
        )
        frames_procesados += 1

    t1 = time.perf_counter()
    cap.release()

    if frames_procesados == 0:
        return {"error": "No se pudieron leer fotogramas del video"}

    total = t1 - t0
    promedio = total / frames_procesados
    fps = 1.0 / promedio if promedio > 0 else 0.0
    return {
        "video": video_path,
        "fotogramas": frames_procesados,
        "tiempo_total_s": round(total, 4),
        "tiempo_promedio_ms": round(promedio * 1000.0, 2),
        "fps": round(fps, 2),
    }


def main():
    print("============================================================")
    print("   BENCHMARK Y ESTRÉS - NATALY VISION SDK (Actualizado)")
    print("============================================================")

    cfg = cargar_configuracion()
    print(f"Hardware: {platform.system()} {platform.machine()} | "
          f"Python {platform.python_version()} | CPU lógicos: {os.cpu_count()}")
    print(f"Configuración: umbral={cfg.get('umbral_confianza')} | "
          f"intervalo_tracker={cfg.get('intervalo_inferencia_con_objetivo')}")
    print()

    # Imagen normal
    img_normal = cv2.imread("bus.jpg")
    if img_normal is None:
        print("Error: Necesitas tener 'bus.jpg' en la carpeta.")
        sys.exit(1)
    img_normal = cv2.resize(img_normal, (640, 360))

    # Imagen larga distancia (si no existe, usamos bus.jpg)
    img_larga_path = "test_distancia.jpg" if os.path.exists("test_distancia.jpg") else "bus.jpg"
    img_larga = cv2.imread(img_larga_path)
    if img_larga is None:
        img_larga = img_normal
    img_larga = cv2.resize(img_larga, (640, 360))

    resultados = {
        "entorno": {
            "sistema": platform.system(),
            "arquitectura": platform.machine(),
            "python": platform.python_version(),
            "cpu_logicos": os.cpu_count(),
        },
        "modo_normal_puro": medir_inferencia_pura(img_normal, 10, False),
        "modo_larga_distancia_puro": medir_inferencia_pura(img_larga, 5, True),
        "modo_normal_con_tracker": medir_con_tracker(img_normal, 20),
        "video_people_detection": medir_video("people-detection.mp4", max_frames=30),
    }

    n = resultados["modo_normal_puro"]
    l = resultados["modo_larga_distancia_puro"]
    t = resultados["modo_normal_con_tracker"]
    v = resultados["video_people_detection"]

    print("--- RESULTADOS ---")
    print(f"[1] Modo Normal (inferencia pura, 10 fotos, {img_normal.shape[1]}x{img_normal.shape[0]}):")
    print(f"    {n['tiempo_promedio_ms']} ms/foto -> {n['fps']} FPS")
    print()
    print(f"[2] Modo Larga Distancia / Slicing (inferencia pura, 5 fotos, {img_larga_path}):")
    print(f"    {l['tiempo_promedio_ms']} ms/foto -> {l['fps']} FPS")
    print()
    print(f"[3] Modo Normal con Tracker IoU activo (20 fotogramas, intervalo={cfg.get('intervalo_inferencia_con_objetivo')}):")
    print(f"    {t['tiempo_promedio_ms']} ms/frame -> {t['fps_efectivo']} FPS efectivos")
    print()

    if "error" in v:
        print(f"[4] Video people-detection.mp4: {v['error']}")
    else:
        print(f"[4] Estrés con video real ({v['video']}, {v['fotogramas']} fotogramas, end-to-end):")
        print(f"    {v['tiempo_promedio_ms']} ms/frame -> {v['fps']} FPS")

    with open("benchmark_resultados.json", "w", encoding="utf-8") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2)

    print("\nResultados guardados en: benchmark_resultados.json")


if __name__ == "__main__":
    main()
