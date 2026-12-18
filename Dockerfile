# Imagen base ligera de Python
FROM python:3.10-slim

# Variables de entorno:
# - PYTHONUNBUFFERED: logs en tiempo real
# - SIMULATION_MODE: arranca en modo simulación por defecto
ENV PYTHONUNBUFFERED=1 \
    SIMULATION_MODE=true

# Dependencias del sistema necesarias para OpenCV y pymavlink
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libxml2 \
    libxslt1-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copiamos primero requirements para aprovechar la caché de Docker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiamos el resto del proyecto
COPY . /app

# Permisos de instalación y creación de usuario no-root
RUN chmod +x install.sh && \
    useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 5000

# Chequeo de salud al endpoint /telemetry cada 30s
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/telemetry', timeout=3)" || exit 1

# Arranque (main.py usa Waitress automáticamente)
CMD ["python", "main.py"]
