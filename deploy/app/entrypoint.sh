#!/bin/sh
# Arranque de la aplicación BecaNexo en el contenedor (finales de línea LF).
# Con la orden por defecto («gunicorn»): espera a la base, prepara el modelo local, migra, recopila estáticos y
# arranca gunicorn. Cualquier otra orden se ejecuta tal cual (por ejemplo, «python manage.py test ...»).
# Los registros van a la salida estándar y nunca muestran contraseñas ni claves.
set -eu

cd /app/backend

log() {
    printf '%s [becanexo] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"
}

if [ "${1:-gunicorn}" != "gunicorn" ]; then
    exec "$@"
fi

log "Esperando a PostgreSQL en ${DB_HOST:-?}:${DB_PORT:-5432}..."
python - <<'PY'
import os, sys, time
import psycopg

for intento in range(60):
    try:
        psycopg.connect(host=os.environ["DB_HOST"], port=int(os.environ.get("DB_PORT") or 5432),
                        dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"],
                        password=os.environ.get("DB_PASSWORD", ""), connect_timeout=3).close()
        break
    except psycopg.OperationalError:
        time.sleep(2)
else:
    sys.exit("La base de datos no respondió en 2 minutos.")
PY
log "Base de datos disponible."

# Modelo semántico local: se descarga solo si falta (en el volumen), con su verificación SHA-256 y la comprobación de AVX2
# del procesador donde realmente corre. Si ya está, se vuelven a comprobar las huellas.
python - <<'PY'
import hashlib, importlib.util, sys

spec = importlib.util.spec_from_file_location("descarga_modelo", "/app/backend/scripts/download_semantic_model.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)

def log(texto):
    print("[becanexo] " + texto, flush=True)

avx2 = d.tiene_avx2()
if avx2 is False:
    sys.exit("Este procesador no tiene AVX2; el modelo aprobado (model_quint8_avx2.onnx) lo necesita.")
log("AVX2: " + ("disponible" if avx2 else "no se pudo determinar"))

presentes = (d.ROOT / "manifest.json").is_file() and all((d.ROOT / n).is_file() for n in d.FILES)
if not presentes:
    log("Modelo ausente en el volumen: descargando la revisión aprobada " + d.REVISION[:12] + "...")
    d.main()
else:
    for nombre, esperado in d.EXPECTED_SHA256.items():
        with (d.ROOT / nombre).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != esperado:
                sys.exit("La huella SHA-256 de " + nombre + " no coincide. Borra el volumen del modelo y vuelve a arrancar.")
    log("Modelo presente en el volumen; huellas SHA-256 verificadas.")
PY

log "Aplicando migraciones..."
python manage.py migrate --noinput
log "Recopilando estáticos en ${DJANGO_STATIC_ROOT:-?}..."
python manage.py collectstatic --noinput --verbosity 0

log "Arrancando gunicorn: ${GUNICORN_WORKERS:-1} proceso(s) x ${GUNICORN_THREADS:-4} hilos."
# Un proceso por defecto: una sola copia del modelo en memoria (~480 MB por proceso). La aplicación solo es accesible
# desde la red interna de Compose (el proxy), por eso se aceptan las cabeceras X-Forwarded-* de cualquier origen interno.
# El registro de accesos omite la cadena de consulta y el Referer (podrían contener enlaces de restablecimiento).
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --worker-class gthread \
    --workers "${GUNICORN_WORKERS:-1}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --timeout "${GUNICORN_TIMEOUT:-120}" \
    --graceful-timeout 30 \
    --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}" \
    --access-logfile - \
    --error-logfile - \
    --access-logformat '%(t)s "%(m)s %(U)s" %(s)s %(B)s %(M)sms'
