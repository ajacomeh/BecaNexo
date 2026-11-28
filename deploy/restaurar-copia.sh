#!/bin/sh
# Restaura una copia filtrada (deploy/copia-filtrada/crear_copia_demo.py) en la pila de deploy/docker-compose.yml.
# Sirve para la primera carga y para el «refresco final de datos». Finales de línea LF.
#   sh deploy/restaurar-copia.sh /ruta/demo_<fecha>.dump        (con /ruta/demo_<fecha>.dump.sha256 al lado)
# Pasos: verifica el SHA-256 antes de tocar nada; detiene la aplicación (no la base); restaura con
# pg_restore --clean --if-exists --no-owner --no-privileges en el servicio db; vuelve a iniciar la aplicación;
# comprueba con manage.py migrate --check y muestra el conteo de usuarios y convocatorias.
set -eu

VOLCADO="${1:?Uso: sh deploy/restaurar-copia.sh <volcado.dump>}"
SUMA="$VOLCADO.sha256"
DIR="$(cd "$(dirname "$0")" && pwd)"
compose() { docker compose -f "$DIR/docker-compose.yml" "$@"; }
log() { printf '[restaurar] %s\n' "$*"; }

[ -f "$VOLCADO" ] || { log "No existe el volcado: $VOLCADO"; exit 1; }
[ -f "$SUMA" ] || { log "Falta $SUMA (SHA-256 del volcado)."; exit 1; }
esperado="$(cut -d' ' -f1 < "$SUMA" | tr -d '\r\n')"
actual="$(sha256sum "$VOLCADO" | cut -d' ' -f1)"
if [ "$esperado" != "$actual" ]; then
    log "El SHA-256 NO coincide: no se toca nada."
    exit 1
fi
log "SHA-256 verificado: $actual"

[ -n "$(compose ps -q --status running db)" ] || { log "El servicio db no está en marcha: docker compose up -d primero."; exit 1; }

log "Deteniendo la aplicación (la base sigue en marcha)..."
compose stop app
compose cp "$VOLCADO" db:/tmp/restaurar.dump
log "Restaurando con pg_restore --clean --if-exists --no-owner --no-privileges..."
if ! compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-privileges --exit-on-error /tmp/restaurar.dump; rc=$?; rm -f /tmp/restaurar.dump; exit $rc'; then
    log "pg_restore falló. La aplicación queda detenida; revisa el error antes de volver a iniciarla."
    exit 1
fi

log "Iniciando la aplicación..."
compose start app
contenedor="$(compose ps -q app)"
i=0
until [ "$(docker inspect -f '{{.State.Health.Status}}' "$contenedor")" = healthy ]; do
    i=$((i + 1))
    if [ "$i" -gt 120 ]; then log "La aplicación no quedó sana en 10 minutos: docker compose logs app"; exit 1; fi
    sleep 5
done

compose exec -T app python manage.py migrate --check
compose exec -T app python manage.py shell -c "from usuarios.models import Usuario; from convocatorias.models import Convocatoria; print('[restaurar] usuarios:', Usuario.objects.count(), '· convocatorias:', Convocatoria.objects.count())"
log "Listo."
