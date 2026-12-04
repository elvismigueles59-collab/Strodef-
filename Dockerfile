# Usamos una imagen ligera de Python basada en Debian
FROM python:3.9-slim

# Instalamos las librerías del sistema necesarias para OpenCV y pymavlink
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    libxml2 \
    libxslt1-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Creamos una carpeta de trabajo dentro del contenedor
WORKDIR /app

# Copiamos todos los archivos de tu repositorio al contenedor
COPY . /app

# Instalamos las dependencias de Python (tus requerimientos)
RUN pip install --no-cache-dir -r requirements.txt

# Damos permisos de ejecución a tu script de instalación
RUN chmod +x install.sh

# Exponemos el puerto 5000 para que el Dashboard Web funcione
EXPOSE 5000

# El comando por defecto que se ejecuta al encender el contenedor
CMD ["python", "main.py"]
