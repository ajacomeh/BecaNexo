# BecaNexo — instrucciones de instalación y ejecución local

> **Nota sobre este documento.** Es la guía del paquete de entrega de la versión v1.1 (01/12/2026). Ese paquete se distribuyó aparte del repositorio y contenía una base de demostración (`base_datos/`) y un archivo con dos cuentas de prueba. **Ninguno de los dos está en este repositorio.** Para instalar desde el repositorio con el catálogo publicado, sigue la sección «Restaurar el proyecto desde cero» del [README](../README.md) y el [LEEME del catálogo](../backend/convocatorias/fixtures/LEEME.md). Los apartados de requisitos, configuración de `backend\.env`, frontend, modelo semántico, pruebas y problemas frecuentes valen igual para ambas instalaciones.

BecaNexo recomienda becas a ciudadanos ecuatorianos. Combina un catálogo de convocatorias de entidades ecuatorianas, reglas explícitas de elegibilidad y similitud semántica calculada con un modelo local. Esta guía permite ejecutar la versión final (**v1.1**) en un equipo propio con los datos de demostración incluidos.

## Contenido del paquete

| Carpeta o archivo | Contenido |
|---|---|
| `codigo_fuente/` | Código completo de la versión v1.1: `backend/` (Django 5.2 y Django REST Framework), `frontend/` (React con Vite y Tailwind CSS), `docs/`, `deploy/` y `scripts/`. Incluye el modelo semántico local en `codigo_fuente/.local-models/miniLM-multilingual/`. |
| `base_datos/becanexo.dump` | Base de datos de demostración en formato `pg_dump -Fc`. Es el formato recomendado. |
| `base_datos/becanexo.sql` | La misma base en SQL plano, como alternativa. |
| `CREDENCIALES_DE_PRUEBA.txt` | Las dos cuentas de prueba: un postulante y un administrador. |

La base de datos contiene el catálogo completo: convocatorias, opciones de estudio, beneficios, requisitos, instituciones, catálogos de países, idiomas y áreas, vectores semánticos e historial de rastreo. **Solo tiene las dos cuentas de prueba**: no hay datos personales reales, sesiones abiertas ni correos pendientes.

## 1. Requisitos

| Componente | Versión | Comprobación |
|---|---|---|
| Python | 3.13 | `py -3.13 --version` (Windows) o `python3.13 --version` |
| Node.js | 24 LTS, con npm | `node --version` (debe empezar por `v24`) |
| PostgreSQL | 16, con `psql` y `pg_restore` | `psql --version` |

- Hay que tener unos 1,5 GB libres en disco: las dependencias de Python y Node ocupan la mayor parte.
- La guía usa Windows y PowerShell. En Linux o macOS los pasos son iguales: cambia `.venv\Scripts\python.exe` por `.venv/bin/python` y `copy` por `cp`.
- Usa siempre `127.0.0.1` en el navegador, no `localhost`, porque las cookies de sesión van ligadas a ese nombre.

Descomprime el paquete en una carpeta sin espacios raros, por ejemplo `C:\BecaNexo_Entrega\`. Todos los comandos siguientes se ejecutan desde esa carpeta, salvo que se indique otra.

## 2. Base de datos

### 2.1 Crear el usuario y la base

Abre `psql` como administrador de PostgreSQL (el usuario `postgres` de la instalación):

```powershell
psql -h 127.0.0.1 -U postgres
```

Dentro de `psql`, elige una contraseña propia para el usuario de la aplicación:

```sql
CREATE ROLE becanexo_app LOGIN PASSWORD 'escribe-aqui-una-contraseña';
CREATE DATABASE becanexo_db OWNER becanexo_app ENCODING 'UTF8' TEMPLATE template0;
\q
```

### 2.2 Restaurar el volcado

```powershell
pg_restore -h 127.0.0.1 -U becanexo_app -d becanexo_db --no-owner --no-privileges --exit-on-error base_datos\becanexo.dump
```

Pide la contraseña de `becanexo_app`. Si no aparece ningún error, la restauración terminó bien.

Alternativa con el SQL plano:

```powershell
psql -h 127.0.0.1 -U becanexo_app -d becanexo_db -v ON_ERROR_STOP=1 -f base_datos\becanexo.sql
```

Comprobación rápida: el resultado debe ser `2 | 75`, es decir, 2 cuentas y 75 convocatorias.

```powershell
psql -h 127.0.0.1 -U becanexo_app -d becanexo_db -c "select (select count(*) from \"MAE_USUARIO\") as cuentas, (select count(*) from \"MAE_CONVOCATORIA\") as convocatorias;"
```

## 3. Backend (Django)

### 3.1 Entorno de Python y dependencias

```powershell
cd codigo_fuente
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 3.2 Configuración: `backend\.env`

Copia la plantilla y edítala:

```powershell
copy backend\.env.example backend\.env
```

Primero genera una clave secreta propia (cada instalación debe tener la suya):

```powershell
.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Rellena `backend\.env` con estos valores, y deja el resto como viene en la plantilla:

```ini
DJANGO_SECRET_KEY=<la clave generada con el comando anterior>
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

DB_NAME=becanexo_db
DB_USER=becanexo_app
DB_PASSWORD=<la contraseña elegida en el paso 2.1>
DB_HOST=127.0.0.1
DB_PORT=5432

SESSION_COOKIE_SECURE=False
CSRF_COOKIE_SECURE=False

# Carpeta privada (ruta absoluta) donde el rastreador guarda los documentos que descarga. Créala antes.
RASTREO_STORAGE_ROOT=C:\BecaNexo_datos\rastreo

# Correo desactivado: no hace falta ninguna cuenta de correo.
AVISOS_CORREO_HABILITADOS=False
GMAIL_SMTP_USER=
GMAIL_APP_PASSWORD=
BECANEXO_PUBLIC_BASE_URL=http://127.0.0.1:5173
```

Guarda `backend\.env` en UTF-8 **sin BOM**. El Bloc de notas de Windows 11 lo guarda así por defecto. Si escribes el archivo con PowerShell, no uses `Set-Content -Encoding utf8`, porque añade un BOM y Django avisa con «Invalid line» en la primera línea.

Crea la carpeta del rastreo:

```powershell
New-Item -ItemType Directory -Force C:\BecaNexo_datos\rastreo
```

Sobre el correo:
- Con `GMAIL_SMTP_USER` y `GMAIL_APP_PASSWORD` vacíos, la aplicación no envía correos: los muestra en la consola del backend. Por ejemplo, el enlace de «¿Olvidaste tu contraseña?» aparece en esa ventana.
- Los avisos por correo de becas nuevas se quedan desactivados con `AVISOS_CORREO_HABILITADOS=False`.

### 3.3 Comprobar y arrancar

```powershell
.\.venv\Scripts\python.exe backend\manage.py check
.\.venv\Scripts\python.exe backend\manage.py migrate --check
.\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000
```

- `check` debe responder «System check identified no issues».
- `migrate --check` no debe mostrar nada y debe terminar sin error, porque la base restaurada ya tiene todas las migraciones. No hace falta ejecutar `migrate`.
- Deja esta ventana abierta: es el backend en `http://127.0.0.1:8000`.

## 4. Frontend (React y Vite)

En **otra** ventana de PowerShell:

```powershell
cd codigo_fuente\frontend
npm ci
npm run dev
```

- `npm ci` instala exactamente las versiones del `package-lock.json`. Solo hace falta la primera vez.
- Si PowerShell bloquea `npm` por la política de ejecución, usa `npm.cmd ci` y `npm.cmd run dev`.
- El frontend queda en **http://127.0.0.1:5173** y reenvía `/api` al backend del puerto 8000. Los dos puertos tienen que estar libres.

## 5. Entrar con cada rol

Abre **http://127.0.0.1:5173/login** y usa las cuentas de `CREDENCIALES_DE_PRUEBA.txt`.

**Postulante** (`postulante.prueba@example.com`):
- **Catálogo y recomendaciones.** En **Becas**, el modo «Para ti · IA» recomienda becas según el perfil, con explicaciones de requisitos y afinidad.
- **Perfil y preferencias.** El perfil de prueba ya está completo: formación, experiencia, idiomas, áreas, preferencias y destino.
- **Detalle de una beca.** Muestra la comparación de requisitos y las «Becas similares».
- **Favoritos** y **notificaciones**.

**Administrador** (`admin.prueba@example.com`):
- **Gestión de convocatorias e instituciones.** Incluye crear, editar, validar y publicar, y las sugerencias automáticas para completar borradores.
- **Supervisión del rastreo.** Muestra el historial de ejecuciones, los accesos, las incidencias y los borradores generados por el rastreo.
- **Lanzamiento manual del rastreo.** Conecta con el sitio público SIAU de la SENESCYT, así que requiere Internet. La fuente tiene una frecuencia mínima de 12 horas entre capturas.
- **Panel de Django.** También puede entrar en `http://127.0.0.1:8000/admin/`.

## 6. Verificación rápida

1. `http://127.0.0.1:8000/api/becas/` devuelve un JSON con `"count"` mayor que 0. Son las becas que se muestran por defecto.
2. En `http://127.0.0.1:5173/becas` se ve el catálogo sin iniciar sesión.
3. **Postulante:** inicia sesión con la cuenta de postulante, abre una beca y comprueba que aparecen la comparación de requisitos y el bloque «Becas similares».
4. **Administrador:** inicia sesión con la cuenta de administrador y entra en la gestión de convocatorias y en la supervisión del rastreo.

## 7. Modelo semántico local

Las recomendaciones «Para ti · IA», las «Becas similares» y las sugerencias para completar borradores usan un modelo de embeddings que se ejecuta **en el propio equipo**, sin servicios externos ni de pago:
- modelo: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, en formato ONNX cuantizado;
- licencia: Apache-2.0.

El paquete ya lo incluye en `codigo_fuente\.local-models\miniLM-multilingual\` (unos 119 MB), que es la ruta que la configuración usa por defecto. Si se borra, se puede volver a descargar, en la misma revisión fijada, con:

```powershell
.\.venv\Scripts\python.exe backend\scripts\download_semantic_model.py
```

Sin el modelo, el resto de la aplicación funciona igual. Solo se desactivan las funciones semánticas y se muestra un aviso.

## 8. Pruebas automáticas (opcional)

- **Frontend**, desde `codigo_fuente\frontend`: `npm run lint`, `npm test` y `npm run build`.
- **Backend:**
  - Necesita un usuario de PostgreSQL con permiso para crear bases, porque las pruebas crean y borran `test_becanexo_db`. Concédeselo una vez como `postgres`, con `ALTER ROLE becanexo_app CREATEDB;`.
  - Después, desde `codigo_fuente\backend`:

    ```powershell
    $env:DJANGO_SETTINGS_MODULE = 'config.settings_ci'
    $env:RASTREO_STORAGE_ROOT_PRUEBAS = 'C:\BecaNexo_datos\rastreo_pruebas'
    ..\.venv\Scripts\python.exe manage.py test --noinput
    ```

  - Las pruebas tardan unos 15-20 minutos y no modifican `becanexo_db`.

## 9. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `pg_restore: error: connection ... failed` | Comprueba que PostgreSQL 16 está en marcha, y el usuario y la contraseña del paso 2.1. |
| `django.core.exceptions.ImproperlyConfigured` al arrancar | Falta una variable en `backend\.env`, normalmente `DJANGO_SECRET_KEY` o `DB_PASSWORD`. |
| El inicio de sesión responde 403 | Abre el sitio en `http://127.0.0.1:5173`, no en `localhost`, y recarga la página. |
| `Port 5173 is already in use` o el backend no arranca en el 8000 | Cierra el programa que ocupa ese puerto. Vite no cambia de puerto por su cuenta. |
| «Becas similares» no aparece | Comprueba que existe `codigo_fuente\.local-models\miniLM-multilingual\onnx\model_quint8_avx2.onnx` (apartado 7). |
| El rastreo manual dice que «aún no corresponde por frecuencia» | La fuente admite una captura cada 12 horas. Es el comportamiento esperado. |

## Notas

- Los documentos que el rastreador descargó en su momento (HTML y PDF públicos) no se incluyen: el historial conserva sus metadatos y huellas. Un rastreo nuevo guarda sus documentos en `RASTREO_STORAGE_ROOT`.
- El sistema no realiza postulaciones ni adjudica becas: enlaza a la convocatoria oficial de cada entidad.
