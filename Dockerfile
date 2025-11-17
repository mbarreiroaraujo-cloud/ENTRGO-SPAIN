FROM python:3.11-slim

# Metadata
LABEL maintainer="NAM Team"
LABEL description="NAM - Neural Adaptive Motor System"

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

# Crear directorio de trabajo
WORKDIR /app

# Copiar requirements
COPY requirements.txt .

# Instalar dependencias Python
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código fuente
COPY src/ ./src/
COPY config/ ./config/

# Crear directorios de datos
RUN mkdir -p /data/nam/models /data/nam

# Variables de entorno
ENV PYTHONPATH=/app
ENV NAM_CONFIG_PATH=/config/nam_config.json

# Exponer puerto para APIs (si se necesita)
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python3 -c "import redis; r = redis.Redis(host='redis', port=6379); r.ping()" || exit 1

# Comando por defecto
CMD ["python3", "-m", "src.nam.decision.decision_engine"]
