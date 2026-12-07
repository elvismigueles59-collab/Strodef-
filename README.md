[*Read this in English*](README_EN.md)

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

## 🐳 Instalación con Docker (Recomendada)

Si no quieres preocuparte por instalar dependencias manualmente, usa Docker.

Paso 1: Construye la imagen (no olvides el punto al final).

    docker build -t nataly-vision .

Paso 2: Ejecuta el contenedor.

    docker run -it --device=/dev/video0 nataly-vision

## 💻 Instalación Manual (Termux / Linux)

Si prefieres correrlo directamente en tu sistema:

Paso 1: Clona el repositorio.

    git clone https://github.com/elvismigueles59-collab/Strodef-.git
    cd Strodef-

Paso 2: Instala las dependencias del sistema (solo en Termux).

    pkg install python python-pip opencv-python python-numpy termux-api libxml2 libxslt -y

Paso 3: Instala las librerías de Python.

    pip install -r requirements.txt
    pip install pymavlink==2.4.43

Paso 4: Ejecuta el sistema.

    python main.py

## 📬 Contacto y Colaboración

¿Tienes preguntas, sugerencias o quieres colaborar en el proyecto? 

Puedes contactarme directamente a través de mi correo electrónico:

* **Email:** elvismigueles59@gmail.com
