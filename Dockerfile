# --- Etapa 1: compilar el panel React (frontend/dist no se versiona en Git) ---
FROM node:24-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Etapa 2: Gateway FastAPI ---
FROM python:3.12-slim

WORKDIR /app

# Instalar dependencias del sistema, fuentes TTF para tarjetas PNG y cliente postgresql
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    postgresql-client \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Instalar dependencias Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el código del proyecto y el panel compilado
COPY . .
COPY --from=frontend /frontend/dist ./frontend/dist

# Exponer el puerto del Gateway FastAPI
EXPOSE 8001

# Ejecución en producción sin --reload para ahorrar RAM y procesos WatchFiles
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
