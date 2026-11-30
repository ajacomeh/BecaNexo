# Despliegue del demo con Docker

Desde la v1.1 (28/11/2026), `deploy/` empaqueta BecaNexo para un **demo temporal** en un VPS Linux x86-64 con AVX2 (referencia: 2 vCPU y 4 GB de RAM). El demo se mantiene hasta pocos días después de la sustentación del 10/12/2026. Todo corre con Docker Compose. El equipo Windows del proyecto no cambia: sigue con su runserver, su Vite y sus tareas programadas.

Las variables y ajustes de producción del paso 12 están en [despliegue en Linux](despliegue-linux.md). Los datos del servidor (catálogo completo y 3 cuentas) se generan y cargan como se explica en [copia filtrada](copia-filtrada-demo.md), con `deploy/restaurar-copia.sh`. El procedimiento paso a paso del día del despliegue está en el [manual del VPS](despliegue-demo-vps.md).

## Servicios

| Servicio | Imagen | Qué hace | Puertos |
|---|---|---|---|
| `web` | `becanexo-web:demo` (`deploy/web/Dockerfile`) | Caddy 2.10. Sirve el frontend compilado (Node 24, `npm ci` y `npm run build`, en una etapa previa) y devuelve `index.html` en las rutas de la aplicación. También sirve `/static/` desde el volumen de estáticos y reenvía `/api/` a la aplicación con `X-Forwarded-For` y `X-Forwarded-Proto`. Bloquea `/admin/` (404) y añade `X-Content-Type-Options`, `Referrer-Policy` y `X-Frame-Options`. Con un dominio real obtiene el certificado HTTPS automáticamente. | El único que publica puertos. |
| `app` | `becanexo-app:demo` (`deploy/app/Dockerfile`) | Python 3.13 slim con usuario sin privilegios (uid 10001). Ejecuta Django con gunicorn (`backend/requirements-prod.txt`) y el modelo local MiniLM ONNX. | Ninguno: solo red interna. |
| `db` | `postgres:16` | Base de datos, en el volumen `db_datos`, con comprobación de salud. | Ninguno. |

Volúmenes nombrados (nunca carpetas de Windows): `db_datos`, `modelo`, `estaticos`, `caddy_datos` y `caddy_config`.

### Arranque de la aplicación (`deploy/app/entrypoint.sh`)

1. Espera a PostgreSQL (hasta 2 minutos).
2. Comprueba el modelo:
   - Si falta en el volumen `modelo`, lo descarga con `backend/scripts/download_semantic_model.py`. El script verifica las huellas SHA-256 y comprueba AVX2 en la CPU donde realmente corre.
   - Si ya está, vuelve a verificar sus huellas.
   - Sin AVX2, o con huellas distintas, la aplicación no arranca.
3. Aplica las migraciones y ejecuta `collectstatic` hacia el volumen de estáticos.
4. Arranca gunicorn con `GUNICORN_WORKERS` procesos (por defecto 1) y `GUNICORN_THREADS` hilos (por defecto 4), con un tiempo de espera de 120 s.
   - Un solo proceso significa una sola copia del modelo, de unos 480 MB. La carga del modelo es segura con varios hilos: un candado evita cargas duplicadas.

Los registros van a la salida estándar (`docker compose logs`) y nunca muestran contraseñas. El registro de accesos omite la cadena de consulta, el Referer y la IP del cliente. Además, la imagen fija `ORT_DISABLE_TELEMETRY=1`: en Linux, onnxruntime 1.31 trae telemetría hacia Microsoft.

Los finales de línea LF están garantizados de dos formas:
- `.gitattributes` fija `eol=lf` para `*.sh`, `Dockerfile`, `Caddyfile`, `docker-compose.yml`, `.dockerignore` y `deploy/.env.demo.example`.
- Los Dockerfile eliminan además cualquier CR del entrypoint y del Caddyfile.

`.dockerignore` deja fuera del contexto de construcción los `.env`, los volcados, `node_modules` y `dist`.

## Construir y levantar

Desde la raíz del repositorio:

```sh
cp deploy/.env.demo.example deploy/.env      # completar DJANGO_SECRET_KEY y DB_PASSWORD (y el resto en el servidor)
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml ps     # app y db «healthy»
docker compose -f deploy/docker-compose.yml logs -f app
```

La primera vez, la aplicación descarga el modelo (unos 127,5 MB); las siguientes, lo reutiliza del volumen. `deploy/.env` y cualquier `*.dump` o `*.sql` en `deploy/` están en `.gitignore`: nunca se versionan.

**Prueba local:** con los valores del ejemplo, el sitio queda en `http://127.0.0.1:8080` (y 8443), solo accesible desde el propio equipo.

**Servidor real:**
1. Apuntar el DNS del dominio al VPS.
2. En `deploy/.env`:
   - `BECANEXO_SITE_ADDRESS=<dominio>`, `WEB_PUERTO_HTTP=80` y `WEB_PUERTO_HTTPS=443`;
   - `DJANGO_ALLOWED_HOSTS=<dominio>`;
   - `DJANGO_CSRF_TRUSTED_ORIGINS` y `BECANEXO_PUBLIC_BASE_URL` con `https://<dominio>`;
   - `DJANGO_SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE` y `CSRF_COOKIE_SECURE` en `True`;
   - `DJANGO_SECURE_HSTS_SECONDS=3600`.
3. Abrir los puertos 80 y 443 en el cortafuegos.

Caddy obtiene y renueva el certificado.

**Elección del dominio:** Chrome y Google Safe Browsing pueden marcar como «sitio engañoso» los subdominios gratuitos de servicios como `duckdns.org`. El 30/11/2026 ocurrió con `becanexo.duckdns.org`, mientras que el nombre `sslip.io` del mismo servidor figuraba sin contenido no seguro. Comprueba el nombre en https://transparencyreport.google.com/safe-browsing/search antes de presentar, usa `sslip.io` o un dominio propio para presentaciones y códigos QR, y ten un plan B. Detalle en el [manual del VPS](despliegue-demo-vps.md).

## Variables (`deploy/.env.demo.example`)

| Grupo | Variables | Prueba local | Servidor |
|---|---|---|---|
| Proxy | `BECANEXO_SITE_ADDRESS`, `WEB_PUERTO_HTTP`, `WEB_PUERTO_HTTPS`, `DJANGO_ADMIN_HABILITADO` | `:80`, `127.0.0.1:8080`, `127.0.0.1:8443`, `false` | dominio, `80`, `443`, `false` |
| Django | `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `BECANEXO_PUBLIC_BASE_URL` | `False`, propia, `127.0.0.1,localhost`, `http://127.0.0.1:8080` | `False`, propia, dominio, `https://<dominio>` |
| Proxy de confianza | `DJANGO_BEHIND_PROXY`, `DJANGO_NUM_PROXIES` | `True`, `1` | `True`, `1` |
| HTTPS | `DJANGO_SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `DJANGO_SECURE_HSTS_*` | desactivadas (HTTP) | activadas; HSTS 3600 al principio (la cabecera la pone Django, así que solo sale en las respuestas de `/api/`; las páginas que sirve Caddy no la llevan) |
| Operación | `RASTREO_WEB_LANZAMIENTO_HABILITADO`, `AVISOS_CORREO_HABILITADOS` | `False`, `False` | `False`, `False` |
| Base | `DB_NAME`, `DB_USER`, `DB_PASSWORD` (`DB_HOST=db` lo fija Compose) | propia | propia y larga |
| Correo | `GMAIL_SMTP_USER`, `GMAIL_APP_PASSWORD`, `DJANGO_EMAIL_FILE_PATH` | vacías y `/data/correo` | opcionales |
| gunicorn | `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | `1`, `4`, `120` | igual; no más de 2 procesos con 4 GB |

**Correo de recuperación:**
- **Sin Gmail:** con `DJANGO_EMAIL_FILE_PATH`, los mensajes se guardan dentro del contenedor y no se envían. Así los enlaces no quedan en los registros. Para consultarlos: `docker compose -f deploy/docker-compose.yml exec app sh -c 'ls /data/correo'`.
- **Con Gmail:** completar `GMAIL_*` y dejar vacía `DJANGO_EMAIL_FILE_PATH`, que tiene prioridad.

`/admin/` responde 404 porque el panel de BecaNexo es la propia aplicación, bajo `/gestion`. Con `DJANGO_ADMIN_HABILITADO=true`, Caddy lo reenvía a Django.

## Prueba de humo (`deploy/prueba-de-humo.sh`)

Solo necesita `sh` y `curl`, y sirve igual para la prueba local y el servidor:

```sh
sh deploy/prueba-de-humo.sh                         # http://127.0.0.1:8080
sh deploy/prueba-de-humo.sh https://<dominio>
```

Comprueba lo siguiente:
- el frontend y dos rutas internas de la aplicación (`/becas/1` y `/gestion/convocatorias`);
- las tres cabeceras de seguridad;
- que `/static/` responde y que `/api/becas/` devuelve datos públicos;
- que `/admin/` y `/admin/login/` responden 404;
- el límite de intentos de inicio de sesión: 400 y después 429, y que una IP falsificada en `X-Forwarded-For` no lo evade.

Usa un correo inexistente (`example.invalid`). **Deja la IP que la ejecuta sin poder iniciar sesión un rato: espera 2 minutos sin reintentar; cada intento fallido alarga el bloqueo.**

## Validación local del 28/11/2026 (Docker Desktop, Windows 11)

Validación hecha con una copia desechable de la base de desarrollo, que se eliminó al terminar:

- **Construcción:**
  - `becanexo-app:demo`: 83 s en frío; 538 MB.
  - `becanexo-web:demo`: 85,2 MB. La primera construcción se cortó por falta de memoria en Windows; completarla con caché tomó 20 s.
- **Modelo:** descargado dentro del contenedor Linux (127.536.988 bytes) con AVX2 detectado y huellas SHA-256 verificadas. Sus vectores coinciden con los de Windows con una diferencia de 0,0 a seis decimales.
- **Memoria de la aplicación:**
  - en reposo: 69 MiB;
  - tras la primera petición de «Para ti · IA», que carga el modelo en 1,7 s: 489 MiB;
  - tras 20 peticiones simultáneas: 497 MiB.
- **Memoria del resto:** base unos 55 MiB y proxy unos 14 MiB; la pila completa ronda los 570 MiB.
- **Concurrencia:** las 20 peticiones simultáneas, a «Para ti · IA» y a la comparación, dieron 200 con respuestas idénticas y sin errores.
- **Prueba de humo:** todo correcto. Además, un cliente con otra IP (172.21.0.5) recibió 400 mientras la IP bloqueada recibía 429.
- **Pruebas del backend en Linux:**

  | Módulo | Pruebas |
  |---|---|
  | `usuarios` | 52 OK |
  | `perfiles` | 18 OK |
  | `favoritos` | 8 OK |
  | `notificaciones` | 31 OK |
  | `convocatorias` | 195 OK |
  | 7 módulos habituales de `rastreo` | 96 OK |
  | Lanzamiento web | 44 OK, 1 omitida (solo Windows) |

- **`check --deploy` en el contenedor:** con los valores locales (HTTP), W004, W008, W012 y W016. Con los valores de servidor solo quedan W005 y W021, que son opcionales.

## Límites conocidos

- **Rastreo y correos programados:** no corren en el servidor. El rastreo de SIAU y los avisos por correo siguen en el equipo Windows del proyecto, y en el demo «Iniciar rastreo» está desactivado.
- **Límites de intentos:** su caché vive en la memoria de cada proceso gunicorn. Se reinicia con cada reinicio, y con 2 procesos el límite se duplica.
- **`DJANGO_NUM_PROXIES=1`:** supone que Caddy es el único proxy. Si se añade otro delante, por ejemplo una CDN, hay que ajustarlo.
- **Arquitectura:** el modelo exige x86-64 con AVX2; en ARM no arranca.
- **Docker Desktop en Windows:** comparte la memoria del equipo. Si Windows se queda sin memoria comprometida, la máquina virtual de Docker se reinicia sola. Pasó durante la validación local, con unos 1,0 GB libres de 15,7 GB, y no afecta a un VPS dedicado.

## Parar y destruir

```sh
docker compose -f deploy/docker-compose.yml stop        # parar sin perder datos
docker compose -f deploy/docker-compose.yml down        # quitar contenedores y red (los volúmenes se conservan)
docker compose -f deploy/docker-compose.yml down -v     # destruir también base, modelo, estáticos y certificados
docker image rm becanexo-app:demo becanexo-web:demo     # opcional: quitar las imágenes
```

Al cerrar el demo, después de la sustentación, ejecutar `down -v` en el servidor y borrar `deploy/.env` y el VPS.
