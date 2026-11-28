import time
import cv2
from nataly_vision import detectar_personas

print("=====================================================")
print("   TEST DE VELOCIDAD (BENCHMARK) DE NATALY VISION")
print("=====================================================")

# Cargamos una imagen de prueba
imagen = cv2.imread("bus.jpg")
if imagen is None:
    print("Error: Necesitas tener 'bus.jpg' en la carpeta.")
    exit()

# Calentamiento (la primera vez siempre es más lenta)
detectar_personas(imagen, modo_larga_distancia=False)

# Medimos el tiempo de 10 análisis
tiempo_inicio = time.time()
iteraciones = 10

for _ in range(iteraciones):
    detectar_personas(imagen, modo_larga_distancia=False)

tiempo_fin = time.time()
tiempo_total = tiempo_fin - tiempo_inicio
tiempo_promedio = tiempo_total / iteraciones
fps = 1.0 / tiempo_promedio

print(f"\nResultados:")
print(f"Tiempo total para {iteraciones} fotos: {tiempo_total:.2f} segundos")
print(f"Tiempo promedio por foto: {tiempo_promedio * 1000:.1f} milisegundos")
print(f"Equivalente a: {fps:.1f} FPS en este procesador.")
