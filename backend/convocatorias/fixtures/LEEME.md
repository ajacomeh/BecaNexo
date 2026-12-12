# Catálogo de convocatorias de BecaNexo (fixture)

`catalogo_becanexo_20261211.json` es una exportación del catálogo de becas de BecaNexo en formato *fixture* de Django. Sirve para restaurar el catálogo en una instalación nueva, sin datos de personas.

- **Fecha de corte:** 11/12/2026. Es el catálogo congelado para la defensa del proyecto. La última captura del rastreador es del 10/12/2026 y no añadió versiones nuevas.
- **Tamaño:** 636 827 bytes, 1 314 objetos.
- **SHA-256:** `fc0f7d7ee0cbd883192872037b5818911627c49a716953a1d0d9425e20257530`
- **Generado con:** `manage.py dumpdata` sobre los modelos de la tabla, con `--natural-foreign --natural-primary --indent 1`. Estos modelos no definen claves naturales, así que se conservan las claves primarias originales.

## Qué contiene

| Modelo | Tabla | Objetos |
|---|---|---|
| `perfiles.Pais` | `CAT_PAIS` | 249 |
| `perfiles.Area` | `CAT_AREA` | 11 |
| `perfiles.Idioma` | `CAT_IDIOMA` | 12 |
| `convocatorias.TipoBeca` | `CAT_TIPO_BECA` | 2 |
| `convocatorias.TipoRequisito` | `CAT_TIPO_REQUISITO` | 14 |
| `convocatorias.Institucion` | `MAE_INSTITUCION` | 20 |
| `convocatorias.Convocatoria` | `MAE_CONVOCATORIA` | 95 |
| `convocatorias.ConvocatoriaArea` | `REL_CONVOCATORIA_AREA` | 41 |
| `convocatorias.OpcionEstudio` | `MAE_OPCION_ESTUDIO` | 197 |
| `convocatorias.OpcionPais` | `REL_OPCION_ESTUDIO_PAIS` | 200 |
| `convocatorias.Requisito` | `MAE_REQUISITO` | 382 |
| `convocatorias.Beneficio` | `MAE_BENEFICIO` | 91 |

De las 95 convocatorias:
- **82 son públicas** y 17 aparecen en el catálogo por defecto (plazo confirmado);
- **4 son borradores** pendientes de revisión;
- **9 están pausadas**.

Cada una conserva su estado de revisión y activación, así que las no públicas no se muestran en el catálogo.

Las instituciones con el prefijo «DEMOSTRACIÓN» y las convocatorias que enlazan a `example.org` son datos ficticios de demostración. Se crearon para las pruebas del proyecto.

## Qué NO contiene

- **Personas:** cuentas, perfiles, formación, experiencia, idiomas y preferencias del perfil, favoritos, avisos, correos enviados ni sesiones.
- **Auditoría:** `AUD_EVENTO`, porque registra qué cuenta hizo cada cambio.
- **Vectores semánticos:** se recalculan tras cargar el catálogo.
- **Datos del rastreador:** fuentes, ejecuciones, publicaciones, versiones, documentos descargados, accesos, incidencias, observaciones, propuestas, candidatos ni borradores del rastreo.
  - La fuente SIAU no se incluye porque la base exige que su alta quede auditada a nombre de un administrador, en la misma transacción. Si se quiere rastrear, se da de alta con el comando `rastreo configurar` descrito en [comandos de rastreo](../../../docs/comandos-rastreo.md).
- **Ningún correo de persona.** Los dos correos de contacto de gmail.com que aparecían en las descripciones de las convocatorias 9 y 93 se sustituyeron por «[contacto omitido]», solo en este archivo. Se mantienen tres buzones genéricos de contacto de instituciones (`.edu.ec` y `.gob.ec`), publicados por ellas en sus convocatorias.

## Procedencia y licencia de los datos

Los datos de las convocatorias provienen de **fuentes públicas oficiales**: el portal SIAU de la SENESCYT y los sitios de las instituciones oferentes. Se recopilaron y estructuraron hasta la fecha de corte. Los textos citados (descripciones, requisitos y bases) **pertenecen a sus entidades** y **no están bajo la licencia MIT** del código de este repositorio.

Cada convocatoria enlaza a su fuente oficial (`url_oficial` y, cuando existe, `url_bases`). La información puede haber cambiado después de la fecha de corte: **consulta siempre la fuente oficial** antes de postular. BecaNexo no tramita postulaciones ni adjudica becas.

Si eres titular de alguno de estos textos y quieres que se retire, abre un *issue* en el repositorio.

## Cómo restaurarlo

Hazlo en una base PostgreSQL **nueva y vacía**, configurada en `backend/.env` (ver el [README](../../../README.md)). Desde la raíz del repositorio, en PowerShell:

```powershell
# 1. Crear las tablas.
.\.venv\Scripts\python.exe backend\manage.py migrate --noinput

# 2. Cargar el catálogo. No ejecutes antes cargar_catalogos ni cargar_catalogos_convocatorias:
#    el fixture ya incluye esos catálogos con sus claves.
.\.venv\Scripts\python.exe backend\manage.py loaddata catalogo_becanexo_20261211

# 3. Reajustar las secuencias de las claves primarias (requiere psql en el PATH).
.\.venv\Scripts\python.exe backend\manage.py sqlsequencereset perfiles convocatorias | .\.venv\Scripts\python.exe backend\manage.py dbshell

# 4. Calcular los vectores semánticos de las convocatorias públicas (requiere el modelo local).
.\.venv\Scripts\python.exe backend\scripts\download_semantic_model.py
.\.venv\Scripts\python.exe backend\manage.py calcular_vectores_convocatorias

# 5. Crear la primera cuenta administradora (pide correo, nombre y contraseña).
.\.venv\Scripts\python.exe backend\manage.py createsuperuser
```

Resultado esperado:
- `loaddata` informa «Installed 1314 object(s)»;
- `calcular_vectores_convocatorias` calcula 82 vectores;
- `/api/becas/` devuelve `"count": 17`.

Si el paso 3 se omite, la primera convocatoria o requisito que se cree a mano fallará con una clave duplicada.
