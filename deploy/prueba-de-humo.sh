#!/bin/sh
# Prueba de humo del demo de BecaNexo (finales de línea LF). Solo usa sh y curl; sirve para la prueba local y el servidor.
#   sh deploy/prueba-de-humo.sh                         -> http://127.0.0.1:8080
#   sh deploy/prueba-de-humo.sh https://demo.ejemplo.ec
# Solo lee datos públicos y hace intentos de inicio de sesión FALLIDOS con un correo inexistente (example.invalid)
# hasta recibir 429: deja la IP desde la que se ejecuta bloqueada para iniciar sesión durante ~2 minutos (cada intento
# fallido alarga el bloqueo: hay que esperar sin reintentar).
# Variables opcionales: HUMO_INTENTOS_LOGIN (por defecto 15; debe superar AUTH_LOGIN_RATE, 10/minute por defecto).
set -u

BASE="${1:-http://127.0.0.1:8080}"
BASE="${BASE%/}"
INTENTOS="${HUMO_INTENTOS_LOGIN:-15}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT INT TERM
FALLOS=0

ok()    { printf 'OK    %s\n' "$*"; }
fallo() { printf 'FALLO %s\n' "$*"; FALLOS=$((FALLOS + 1)); }

# pedir RUTA [opciones de curl...]: deja el cuerpo en $TMP/cuerpo, las cabeceras en $TMP/cabeceras y el estado en $ESTADO.
pedir() {
    ruta="$1"; shift
    ESTADO="$(curl -sS -o "$TMP/cuerpo" -D "$TMP/cabeceras" -w '%{http_code}' --max-time 60 "$@" "$BASE$ruta" 2>"$TMP/error")" || ESTADO="000"
}
cabecera() { tr -d '\r' < "$TMP/cabeceras" | grep -i "^$1:" | head -n 1 | cut -d: -f2- | sed 's/^ *//'; }
es_spa()   { grep -q 'id="root"' "$TMP/cuerpo"; }

printf 'Prueba de humo contra %s\n' "$BASE"

pedir /
if [ "$ESTADO" = 200 ] && es_spa; then ok "el sitio responde y sirve el frontend (/ -> 200)"; else fallo "/ -> $ESTADO $(cat "$TMP/error")"; fi

for nombre in X-Content-Type-Options Referrer-Policy X-Frame-Options; do
    valor="$(cabecera "$nombre")"
    if [ -n "$valor" ]; then ok "cabecera $nombre: $valor"; else fallo "falta la cabecera $nombre"; fi
done

pedir /becas/1
if [ "$ESTADO" = 200 ] && es_spa; then ok "ruta interna de la SPA (/becas/1 -> index.html)"; else fallo "/becas/1 -> $ESTADO"; fi
pedir /gestion/convocatorias
if [ "$ESTADO" = 200 ] && es_spa; then ok "ruta interna de la SPA (/gestion/convocatorias -> index.html)"; else fallo "/gestion/convocatorias -> $ESTADO"; fi

pedir /static/admin/css/base.css
if [ "$ESTADO" = 200 ] && grep -q '{' "$TMP/cuerpo"; then ok "/static/ responde (estáticos de collectstatic)"; else fallo "/static/admin/css/base.css -> $ESTADO"; fi

pedir /api/becas/ -H 'Accept: application/json'
if [ "$ESTADO" = 200 ] && grep -q '"results"' "$TMP/cuerpo"; then
    total="$(grep -o '"count": *[0-9]*' "$TMP/cuerpo" | head -n 1 | grep -o '[0-9]*$')"
    ok "/api/becas/ responde con datos públicos (count=${total:-?})"
else
    fallo "/api/becas/ -> $ESTADO"
fi

for ruta in /admin/ /admin/login/; do
    pedir "$ruta"
    if [ "$ESTADO" = 404 ]; then ok "$ruta bloqueado (404)"; else fallo "$ruta -> $ESTADO (debería ser 404)"; fi
done

# Límite de intentos de inicio de sesión por IP real a través del proxy (DJANGO_NUM_PROXIES=1).
pedir /api/auth/csrf/ -c "$TMP/cookies" -b "$TMP/cookies"
token="$(grep -o '"csrfToken": *"[^"]*"' "$TMP/cuerpo" | sed 's/.*"\([^"]*\)"$/\1/')"
if [ -z "$token" ]; then
    fallo "no se obtuvo el token CSRF (/api/auth/csrf/ -> $ESTADO)"
else
    primero=""; n=0; ultimo=""
    while [ "$n" -lt "$INTENTOS" ]; do
        n=$((n + 1))
        pedir /api/auth/login/ -c "$TMP/cookies" -b "$TMP/cookies" -X POST -H 'Content-Type: application/json' \
            -H "X-CSRFToken: $token" -H "Referer: $BASE/login" -H "Origin: $BASE" \
            --data '{"email":"prueba-de-humo@example.invalid","password":"contrasena-incorrecta"}'
        [ -z "$primero" ] && primero="$ESTADO"
        ultimo="$ESTADO"
        [ "$ESTADO" = 429 ] && break
    done
    if [ "$ultimo" = 429 ] && [ "$primero" = 400 ]; then
        ok "inicio de sesión: 400 al principio y 429 en el intento $n (límite por IP)"
        # Una IP falsificada en X-Forwarded-For no evade el límite: el proxy pone la IP real.
        pedir /api/auth/login/ -c "$TMP/cookies" -b "$TMP/cookies" -X POST -H 'Content-Type: application/json' \
            -H "X-CSRFToken: $token" -H "Referer: $BASE/login" -H "Origin: $BASE" -H 'X-Forwarded-For: 203.0.113.77' \
            --data '{"email":"prueba-de-humo@example.invalid","password":"contrasena-incorrecta"}'
        if [ "$ESTADO" = 429 ]; then ok "X-Forwarded-For falsificado no evade el límite (429)"; else fallo "con X-Forwarded-For falsificado -> $ESTADO"; fi
    else
        fallo "inicio de sesión: primer estado $primero, último $ultimo tras $n intentos (se esperaba 400 y luego 429)"
    fi
fi

if [ "$FALLOS" -eq 0 ]; then printf 'Resultado: todo correcto\n'; else printf 'Resultado: %s fallo(s)\n' "$FALLOS"; fi
[ "$FALLOS" -eq 0 ]
