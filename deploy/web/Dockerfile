# Proxy de BecaNexo: compila el frontend con Node 24 y lo sirve con Caddy (HTTPS automático con un dominio real).
# Contexto de construcción: la raíz del repositorio.
FROM node:24-bookworm-slim AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM caddy:2.10-alpine
COPY deploy/web/Caddyfile /etc/caddy/Caddyfile
# Finales de línea LF aunque el árbol de Windows tenga CRLF; luego se valida la sintaxis en la propia construcción.
# /srv/static es el punto de montaje del volumen de estáticos: mismo propietario (uid 10001) que en la aplicación, que
# es quien escribe en él con collectstatic, sea cual sea el contenedor que inicialice el volumen.
RUN sed -i 's/\r$//' /etc/caddy/Caddyfile \
 && mkdir -p /srv/static && chown 10001:10001 /srv/static \
 && caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
COPY --from=frontend /src/dist /srv/frontend
