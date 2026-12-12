# BecaNexo

[![CI](https://github.com/ajacomeh/BecaNexo/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ajacomeh/BecaNexo/actions/workflows/ci.yml)

BecaNexo es un proyecto de tesis de Ingeniería de Software para consultar y recomendar becas a ciudadanos ecuatorianos. Registra únicamente ofertas de entidades ecuatorianas; el destino de estudio puede estar en Ecuador o en otro país. La aplicación **no tramita postulaciones ni adjudica becas**: el postulante debe consultar las bases y postular en el sitio oficial de la entidad oferente.

## Estado del proyecto

- Implementado: cuentas con correo, sesiones y CSRF; recuperación de contraseña de postulantes por correo ([detalle](docs/recuperacion-contrasena.md)); perfil académico; catálogo, detalle, filtros y favoritos; administración de convocatorias; comparación explicable de requisitos agrupada por resultado; recomendaciones con un modelo semántico local; sugerencias para completar borradores (nivel, tipo y posibles duplicados) que el administrador confirma; notificaciones internas y correo con consentimiento.
- Rastreo real: SIAU, con captura manual desde el panel de rastreo y corrida programada diaria. Cada ficha en alcance genera un borrador privado con llenado automático; el administrador lo revisa y lo publica con «Validar y publicar». **Ninguna convocatoria se publica automáticamente**.
- En prueba aislada: conectores UTPL, UPS y portal institucional genérico, y una demostración multifuente con HTTP, HTML y PDF sintéticos. Su existencia en el código no acredita acceso autorizado ni funcionamiento operativo con esos sitios.
- Pendiente: verificar condiciones de acceso y conservación para fuentes adicionales, ampliar la validación con fichas reales autorizadas y medir la calidad de las recomendaciones. La descarga PDF individual está desactivada por defecto.

La versión `0.1.0` de `frontend/package.json` identifica el paquete frontend; el proyecto completo aún no tiene una versión de lanzamiento oficial.

## Flujo de trabajo

### Rastreo de SIAU

- **Captura manual**: en el panel de rastreo del administrador, «Iniciar rastreo» pide un motivo de al menos 10 caracteres y solo está disponible cuando una fuente autorizada ya admite captura por su frecuencia y no hay otra ejecución activa.
- **Corrida programada**: la tarea de Windows `BecaNexo-Rastreo-SIAU` se dispara cada hora y ejecuta `scripts/rastreo-programado.ps1 -Ejecutar`. Solo captura cuando venció la ventana de la fuente (`frecuencia_min` = 720, es decir, 12 horas; el mínimo admitido); antes responde «no corresponde aún» sin hacer peticiones a SIAU.
- **Modos del script**: `-Comprobar` (solo lectura: estado de la programación de la fuente), `-Ejecutar` (lo que lanza la tarea) y `-Revisar` (solo lectura: últimas corridas programadas, si la captura está atrasada más de 2 horas respecto de la hora prevista y el final del registro local).
- **Corridas interrumpidas**: una corrida programada que quedó «en curso» sin latido en los últimos 10 minutos (por ejemplo, por un apagado del equipo) se cierra automáticamente como fallida, con la incidencia `INTERRUMPIDA`, antes de la siguiente. La corrida cerrada sigue consumiendo la ventana de 12 horas.
- **Resumen**: cada corrida programada registra un resumen legible (peticiones, publicaciones observadas, versiones nuevas, candidatos nuevos, borradores creados e incidencias) en `%LOCALAPPDATA%\BecaNexo\rastreo\programador.jsonl`. Ver [comandos de rastreo](docs/comandos-rastreo.md).

### Borrador privado automático

Con `RASTREO_BORRADORES_AUTOMATICOS_HABILITADOS` activo, cada ficha en alcance crea un borrador privado (revisión pendiente, fuera del catálogo). El llenado automático escribe en sus campos y en las listas de requisitos, beneficios y opciones de estudio solo lo que la ficha y las bases en PDF dicen con claridad; lo ambiguo queda como evidencia. Los requisitos se crean sin validar y nunca se sobrescribe lo que el administrador ya editó o vació. De las bases en PDF se toman requisitos, beneficios con importe o porcentaje y obligaciones de la persona becaria. La entidad oferente se asigna cuando la ficha o las bases nombran a una entidad ecuatoriana como oferente, o como la que adjudica o firma el contrato de financiamiento; si no está registrada, se crea con país Ecuador. El comando `completar_borradores` aplica el mismo llenado a borradores existentes. Toda ficha con «beca» en el título genera un borrador privado. Si no nombra una entidad ecuatoriana (oferente extranjero o sin entidad), el borrador nace con la marca «Oferente no ecuatoriano / no consta entidad ecuatoriana» y el nombre detectado como texto, sin registrarlo como entidad. Si la ficha excluye expresamente a ciudadanos ecuatorianos, no hay borrador. El administrador puede descartar un borrador (queda auditado y no se vuelve a crear) o restaurarlo. `crear_borradores_pendientes` crea, de forma idempotente, los borradores de publicaciones que aún no lo tienen (simula por defecto; `--aplicar` guarda).

### Publicación en un clic

«Validar y publicar» comprueba el título, la descripción, el enlace oficial, al menos una opción activa, el contrato de cada requisito, las condiciones comunes duplicadas y los beneficios superpuestos. Sin entidad oferente ecuatoriana asignada, exige la confirmación expresa «Publicar bajo mi responsabilidad» y el catálogo muestra «Oferente: [nombre] (no ecuatoriano)» u «Oferente por confirmar». En la misma operación valida los requisitos activos pendientes y registra el evento de auditoría `confirmar_publicacion` a nombre de quien publica. La primera publicación genera los avisos a los postulantes compatibles.

### Requisitos y comparación

Tipos de requisito: Nacionalidad, Estudios mínimos, Título y área, Edad, Promedio y escala, Idioma y nivel, Experiencia, Dedicación, Disponibilidad de traslado, Residencia, Certificación externa, Documento externo, Otra condición externa y Condición administrativa. La tipificación es estricta: un tipo estructurado solo se usa cuando el texto escribe sus valores; las condiciones que la entidad oferente comprueba en sus registros (becas vigentes, otros programas, sanciones, títulos registrados) son «Condición administrativa», las demás condiciones sin valores son «Otra condición externa» y los documentos son «Documento externo». Los tipos externos nunca dan «cumple» por sí solos. El comando `retipificar_requisitos` vuelve a tipificar los requisitos del llenado con estas reglas.

En el detalle de una beca, el postulante ve sus requisitos agrupados en «No cumples», «Por confirmar» y «Cumplidos», según los datos que declaró.

### Avisos

Al publicar, los postulantes compatibles reciben un aviso interno. El correo es opcional y refleja cada aviso interno creado después de que el postulante lo activa; requiere ese consentimiento, `AVISOS_CORREO_HABILITADOS` y la configuración Gmail; la tarea de Windows `BecaNexo-Notificaciones-Gmail` (`scripts/correo-programado.ps1`) procesa la cola cada cinco minutos. Ver [correo](docs/correo-gmail.md).

## Tecnologías y estructura

| Ruta | Función |
| --- | --- |
| `backend/usuarios`, `backend/perfiles` | Cuentas, autenticación, datos académicos y preferencias |
| `backend/convocatorias`, `backend/favoritos` | Becas, requisitos, comparación, recomendaciones y favoritos |
| `backend/rastreo` | Fuentes, ejecuciones, evidencias, candidatos, propuestas y borradores |
| `backend/notificaciones` | Avisos internos, consentimiento y cola de correo |
| `frontend/src` | Interfaz React con Vite y Tailwind CSS |
| `scripts/` | Automatización local y demostraciones aisladas |

Backend: Python 3.13, Django 5.2, Django REST Framework y PostgreSQL 16. Frontend: React 19, Vite 8, Tailwind CSS 4 y **Node.js 24** (`>=24 <25`). La afinidad temática usa ONNX Runtime en CPU con el modelo preentrenado `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Sus vectores sirven para ordenar por similitud; no son probabilidades de adjudicación ni sustituyen las reglas explícitas de requisitos.

## Instalación local en Windows

Se requiere Python 3.13, PostgreSQL 16 y Node.js 24. Trabaja desde la raíz del repositorio en PowerShell. Crea una base y un usuario PostgreSQL **locales** para esta instalación; no copies la base de desarrollo de otra persona.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edita `backend/.env` **solo en tu equipo** para configurar una clave secreta propia, la conexión PostgreSQL y los hosts locales. No subas ese archivo ni compartas sus valores. **Solo para una base nueva y vacía**, tras verificar el destino configurado, prepara esquema y catálogos:

```powershell
.\.venv\Scripts\python.exe backend\manage.py migrate --noinput
.\.venv\Scripts\python.exe backend\manage.py cargar_catalogos
.\.venv\Scripts\python.exe backend\manage.py cargar_catalogos_convocatorias
```

Consulta [la guía local](docs/ejecucion-local.md) para los recorridos de prueba. Para la afinidad ONNX, descarga los archivos fijados y comprobados por el proyecto:

```powershell
.\.venv\Scripts\python.exe backend\scripts\download_semantic_model.py
```

El modelo queda en `.local-models/`, excluido de Git. La aplicación conserva la comparación de requisitos si el modelo no está disponible. No son necesarias credenciales Gmail para arrancar; sin ellas se utiliza el backend de consola y los avisos por correo están desactivados por defecto.

Inicia backend y frontend en terminales separadas:

```powershell
.\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000
```

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Abre `http://127.0.0.1:5173/`. Usa el mismo host `127.0.0.1` en ambos servicios para conservar las cookies y CSRF. `npm.cmd` evita depender de la política de ejecución de `npm.ps1` en PowerShell.

## Restaurar el proyecto desde cero

Para levantar BecaNexo en otro equipo con el catálogo publicado (95 convocatorias, con fecha de corte 11/12/2026), sin ninguna cuenta ni dato personal:

1. **Dependencias:** Python 3.13, PostgreSQL 16 (con `psql` en el `PATH`) y Node.js 24.
2. **Base y usuario PostgreSQL locales:** crea una base vacía y un usuario propietario con una contraseña propia. Los pasos están en el apartado 2.1 de las [instrucciones de instalación](docs/INSTRUCCIONES_INSTALACION.md).
3. **Entorno de Python y configuración:**

   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   Copy-Item backend\.env.example backend\.env
   ```

   Rellena `backend\.env` **solo en tu equipo**:
   - una `DJANGO_SECRET_KEY` propia;
   - la conexión PostgreSQL del paso 2;
   - una carpeta existente para `RASTREO_STORAGE_ROOT`.

   No subas ese archivo.
4. **Esquema y catálogo:** sigue el [LEEME del catálogo](backend/convocatorias/fixtures/LEEME.md). En resumen:

   ```powershell
   .\.venv\Scripts\python.exe backend\manage.py migrate --noinput
   .\.venv\Scripts\python.exe backend\manage.py loaddata catalogo_becanexo_20261211
   .\.venv\Scripts\python.exe backend\manage.py sqlsequencereset perfiles convocatorias | .\.venv\Scripts\python.exe backend\manage.py dbshell
   ```

   No ejecutes `cargar_catalogos` ni `cargar_catalogos_convocatorias` antes de `loaddata`, porque el fixture ya los incluye.
5. **Modelo semántico y vectores:**

   ```powershell
   .\.venv\Scripts\python.exe backend\scripts\download_semantic_model.py
   .\.venv\Scripts\python.exe backend\manage.py calcular_vectores_convocatorias
   ```

6. **Primer administrador:** `.\.venv\Scripts\python.exe backend\manage.py createsuperuser` (pide correo, nombre y contraseña). Los postulantes se registran desde la propia aplicación.
7. **Arranque:** backend y frontend como en la sección anterior.

El catálogo contiene textos de fuentes oficiales que **no están bajo la licencia MIT** del código. Consulta su procedencia en el LEEME. Los documentos descargados por el rastreador, la auditoría y el historial de rastreo no se publican. Para volver a rastrear, la fuente SIAU se da de alta con `rastreo configurar` ([comandos de rastreo](docs/comandos-rastreo.md)).

## Comprobaciones y demostración

```powershell
.\.venv\Scripts\python.exe backend\manage.py check
```

Las pruebas backend usan una base de pruebas separada; las de frontend están en `frontend/src` y `frontend/e2e`. Consulta [ejecución local](docs/ejecucion-local.md) antes de ejecutar pruebas E2E, porque algunos recorridos históricos escriben datos de demostración en la base configurada. La [demostración multifuente](scripts/demo-multifuente-visual.ps1) utiliza `test_becanexo_fusion_db`, puertos 8001/5174 y correo en memoria; no representa una consulta institucional real.

## Integración continua

El workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) de GitHub Actions se ejecuta en cada pull request sobre `main`, en cada push a `main` y a mano (`workflow_dispatch`). En los pull request, el job «Detectar cambios» decide según los archivos cambiados si hacen falta el backend, el frontend o ninguno; en `main` y a mano se ejecutan siempre ambos. El detalle está en [integración continua](docs/integracion-continua.md).

> **Estado del CI:** integración continua desactivada desde el 11/12/2026, tras la defensa. La última ejecución en `main` (30/11/2026) terminó en verde. La prueba `test_demo_avances` depende de la fecha (sus becas sintéticas vencían el 30/11/2026) y fallaría hoy. Para reactivarla: `gh workflow enable CI`.

- **Backend** en `windows-latest`, porque Windows es la plataforma del proyecto (el lanzador web del rastreo usa `msvcrt`). Instala PostgreSQL 16 en el runner, Python 3.13 y las dependencias, descarga el modelo ONNX fijado con `backend/scripts/download_semantic_model.py` (con caché) y ejecuta `manage.py check`, `makemigrations --check --dry-run` y `manage.py test --noinput`.
- **Frontend** en `ubuntu-latest` con Node 24: `npm ci`, `npm run lint`, `npm test -- --maxWorkers=2` y `npm run build`.

No usa secretos: la clave de Django y la contraseña de PostgreSQL son valores ficticios de una base efímera, y el correo queda en memoria. La configuración de pruebas es [`backend/config/settings_ci.py`](backend/config/settings_ci.py): correo `locmem`, almacén documental temporal (nunca el `RASTREO_STORAGE_ROOT` real) e indicadores de rastreo y correo desactivados. Para usarla en local, desde `backend/`, con un usuario PostgreSQL que pueda crear la base de pruebas:

```powershell
$env:DJANGO_SETTINGS_MODULE = 'config.settings_ci'
..\.venv\Scripts\python.exe manage.py test --noinput
```

Si el usuario local no tiene permiso para crear bases, usa una base de pruebas ya creada con `--keepdb`. Las seis pruebas de `rastreo/test_bases_pdf.py` que necesitan la copia local de los PDF reales se omiten cuando no está disponible.

## Seguridad y alcance operativo

**Linux y producción:** el backend arranca en Linux, y HTTPS detrás de un proxy, HSTS, redirección, `STATIC_ROOT`, límites de intentos con proxies y desactivación del rastreo desde la web se activan solo por variables de entorno. Sin ellas, Windows y el entorno local se comportan igual. Detalle en [despliegue en Linux](docs/despliegue-linux.md).

**Demo con Docker:** `deploy/` empaqueta un demo temporal para un VPS Linux con Docker Compose: Caddy (HTTPS y frontend compilado), Django con gunicorn y el modelo local, y PostgreSQL 16. En el servidor no corren el rastreo ni los correos programados. Guía, variables y prueba de humo en [despliegue con Docker](docs/despliegue-docker.md). Los datos del servidor se generan con la [copia filtrada](docs/copia-filtrada-demo.md), que conserva el catálogo y solo 3 cuentas. El paso a paso está en el [manual del día del despliegue](docs/despliegue-demo-vps.md).

`backend/.env`, `.venv/`, `.local-models/`, `outputs/rastreo/`, `frontend/node_modules/`, `frontend/dist/`, registros y respaldos locales están excluidos por `.gitignore`. El repositorio no contiene las cuentas ni los documentos de la base local. Del catálogo solo publica la exportación sin datos personales descrita en el [LEEME del catálogo](backend/convocatorias/fixtures/LEEME.md). La configuración Gmail y las tareas Windows son opcionales y requieren habilitación explícita; publicar una convocatoria puede generar avisos internos y, con consentimiento y compatibilidad confirmada, entregas de correo.

El rastreo respeta la política y frecuencia de cada fuente, robots, límites HTTP, bloqueos 429/503 y `Retry-After`. El acceso público a una página o un `robots.txt` permisivo no equivalen por sí solos a autorización para capturar y conservar sus contenidos. La documentación técnica está en `docs/`, en particular [rastreo](docs/comandos-rastreo.md), [recomendación](docs/recomendacion-semantica.md) y [correo](docs/correo-gmail.md).

El proyecto se distribuye bajo la licencia MIT (ver [LICENSE](LICENSE)).

## Alcance y trabajo futuro

Quedan fuera del alcance de esta versión:

- Alertas de cambio de formato de la fuente rastreada.
- Control de duplicados entre fuentes (misma beca con el mismo título y cierre en dos fuentes); hoy solo se rastrea SIAU.
- Publicación masiva de convocatorias.
- Avisos al postulante cuando cambia su perfil.
- Avisos internos para el administrador.
- Extracción visual de tablas en las bases.
- Más fuentes institucionales además de SIAU.
- El disparador de inicio de sesión de la tarea programada puede lanzar la corrida justo al reanudar el equipo.
- Una corrida programada interrumpida cuenta como captura de la ventana de 12 horas.
- La tarea programada solo corre con la sesión de Windows abierta y el equipo despierto, o al recuperar disparos perdidos con `StartWhenAvailable`.
