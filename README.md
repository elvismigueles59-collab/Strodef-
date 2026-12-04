# NATALY Vision SDK 🚁
**Sistema de visión artificial autónomo para drones de búsqueda y rescate (SAR).**

NATALY es un SDK (Software Development Kit) diseñado para dotar de inteligencia a drones de bajo costo. Utiliza modelos ligeros (YOLOv8 TFLite) para detectar personas en tiempo real, sin necesidad de conexión a internet, procesando todo a bordo (Edge Computing).

## 📊 Rendimiento y Pruebas de Estrés (Benchmark)
El SDK ha sido validado en entornos Linux (2 vCPU, 1 GB de RAM, equivalentes a una Raspberry Pi 4) con los siguientes resultados:

| Modo de Operación | Tiempo por fotograma | Velocidad (FPS) | Uso Recomendado |
| :--- | :--- | :--- | :--- |
| **Normal (Rápido)** | 65.8 ms | **15.2 FPS** | Patrulla estándar a baja altitud (detección fluida). |
| **Larga Distancia (Slicing)** | 273.2 ms | **3.7 FPS** | Vuelo estacionario (HOLD), búsqueda a más de 12 metros. |

## 🚀 Características Principales
* **Arranque en un solo comando:** Inicia visión, control de vuelo y dashboard simultáneamente.
* **Lógica de Altitud:** Detecta el tamaño del objetivo y ordena descender o mantenerse.
* **Comunicación MAVLink:** Envía comandos reales a autopilotos Pixhawk.
* **Dashboard Integrado:** Interfaz web con telemetría (batería, altitud, orientación) y HUD en video.
* **100% Offline:** Funciona sin internet en el borde (Edge Computing).

## 🛠️ Requisitos
* Python 3.9+ (o Docker)
* Cámara compatible con OpenCV

## 🐳 Instalación con Docker (Recomendada)
Si no quieres preocuparte por instalar dependencias manualmente, usa Docker:

1. Construye la imagen:
```bash
docker build -t nataly-visvision

2. Ejecuta el contenedor:
```bash
docker run -it --device=/dev/video0 nataly-vision

## 🛠️ Instalación rápida (Termux / Linux)

```bash
git clone https://github.com/elvismigueles59-collab/Strodef-.git
cd Strodef-
pkg install python python-pip opencv-python numpy
pip install -r requirements.txt
pip install pymavlink==2.4.43com  


## Contacto

¿Tienes preguntas o quieres colaborar?

· Email: elvismigueles59@gmail.com
