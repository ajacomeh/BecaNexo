# Aplicación BecaNexo (Django + gunicorn + modelo local MiniLM ONNX). Contexto de construcción: la raíz del repositorio.
# El modelo NO se descarga aquí: lo descarga el entrypoint en un volumen, en la CPU donde realmente corre (AVX2).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/tmp/huggingface \
    HF_HUB_DISABLE_TELEMETRY=1 \
    ORT_DISABLE_TELEMETRY=1

# Usuario sin privilegios.
RUN groupadd --system --gid 10001 becanexo \
 && useradd --system --uid 10001 --gid becanexo --home-dir /app --no-create-home --shell /usr/sbin/nologin becanexo

WORKDIR /app/backend

COPY backend/requirements.txt backend/requirements-prod.txt ./
RUN pip install -r requirements-prod.txt

COPY backend/ ./
COPY deploy/app/entrypoint.sh /usr/local/bin/becanexo-entrypoint

# Finales de línea LF garantizados aunque el árbol de Windows tenga CRLF (core.autocrlf), y carpetas de los volúmenes
# con el propietario correcto (un volumen nombrado nuevo hereda el propietario de la carpeta de la imagen).
RUN sed -i 's/\r$//' /usr/local/bin/becanexo-entrypoint \
 && chmod 0755 /usr/local/bin/becanexo-entrypoint \
 && mkdir -p /app/.local-models/miniLM-multilingual /app/outputs /data/static /data/rastreo /data/correo \
 && chown -R becanexo:becanexo /app/.local-models /app/outputs /data

# Rutas dentro del contenedor (el modelo, en la ruta por defecto de settings.SEMANTIC_MODEL_DIR).
ENV SEMANTIC_MODEL_DIR=/app/.local-models/miniLM-multilingual \
    DJANGO_STATIC_ROOT=/data/static \
    RASTREO_STORAGE_ROOT=/data/rastreo

USER becanexo
EXPOSE 8000
ENTRYPOINT ["becanexo-entrypoint"]
CMD ["gunicorn"]
