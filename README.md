# NATALY Vision SDK 🚁
**Sistema de visión artificial autónomo para drones de búsqueda y rescate (SAR).**

NATALY es un SDK (Software Development Kit) diseñado para dotar de inteligencia a drones de bajo costo. Utiliza modelos ligeros (YOLOv8 TFLite) para detectar personas en tiempo real, sin necesidad de conexión a internet, procesando todo a bordo (Edge Computing).

## 📊 Rendimiento y Pruebas de Estrés (Benchmark)
El SDK ha sido validado en entornos Linux (2 vCPU, 1 GB de RAM, equivalentes a una Raspberry Pi 4) con los siguientes resultados:

| Modo de Operación | Tiempo por fotograma | Velocidad (FPS) | Uso Recomendado |
| :--- | :--- | :--- | :--- |
| **Normal (Rápido)** | 65.8 ms | **15.2 FPS** | Patrulla estándar a baja altitud (detección fluida). |
| **Larga Distancia (Slicing)** | 273.2 ms | **3.7 FPS** | Vuelo estacionario (HOLD), búsqueda a más de 12 metros. |

*El modo Larga Distancia se activa automáticamente cuando el dron supera los 12 metros de altitud, usando la técnica de "Slicing" (división de imagen en cuadrantes) para detectar personas que ocupan menos del 1% de la pantalla.*

## 🚀 Características Principales (v5.0)
* **Arranque en un solo comando:** Inicia visión, control de vuelo y dashboard simultáneamente.
* **Modo Diurno y Nocturno:** Procesa video RGB para operaciones de día y permite acoplar filtros térmicos para misiones nocturnas.
* **Lógica de Altitud Autónoma:** Calcula el tamaño del objetivo. Si es muy pequeño (dron alto), ordena descender.
* **Comunicación MAVLink:** Envía comandos de vuelo reales (LOITER, DESCENDER) a controladores Pixhawk.
* **Dashboard Integrado:** Interfaz web local (Flask) para monitoreo en tiempo real.

## 🛠️ Instalación y Despliegue
### Requisitos
* Python 3.9+
* Cámara compatible con OpenCV

### Instalación rápida (Termux / Linux)
```bash
git clone https://github.com/elvismigueles59-collab/Strodef-.git
cd Strodef-
pkg install python python-pip opencv python-numpy termux-api libxml2 libxslt -y
pip install -r requirements.txt
pip install pymavlink==2.4.43
---

### 🐳 Instalación con Docker (Recomendada para Drones)

Si no quieres preocuparte por instalar dependencias manualmente, puedes usar Docker. 

1. Construye la imagen:
   ```bash
   docker build -t nataly-vision .

docker run --rm -it nataly-vision


## Contacto
¿Tienes preguntas o quieres colaborar? 
- **Email:** elvismigueles59@gmail.com
