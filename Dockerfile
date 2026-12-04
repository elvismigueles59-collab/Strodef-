# Usamos una imagen ligera de Python basada en Debian (ideal para Raspberry Pi)
FROM python:3.9-slim

# Instalamos las librerías del sistema que OpenCV necesita para funcionar
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Creamos una carpeta de trabajo dentro del contenedor
WORKDIR /app

# Copiamos todos los archivos de tu repositorio al contenedor
COPY . /app

# Instalamos las dependencias de Python (tus requirements)
RUN pip install --no-cache-dir -r requirements.txt

# Damos permisos de ejecución a tu script de instalación (opcional)
RUN chmod +x install.sh

# El comando por defecto que se ejecuta al encender el contenedor
CMD ["python", "main.py"]