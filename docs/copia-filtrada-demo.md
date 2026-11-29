# Copia filtrada de datos para el demo

Desde la v1.1 (28/11/2026), `deploy/copia-filtrada/crear_copia_demo.py` genera, desde la base real del equipo Windows del proyecto, una copia para el servidor del demo. La copia lleva **el catálogo completo y solo 3 cuentas**. `deploy/restaurar-copia.sh` la carga en la pila de Docker. El procedimiento completo del día del despliegue está en el [manual del VPS](despliegue-demo-vps.md).

## Qué hace el script

1. **Lee la base real solo con `pg_dump -Fc`.** La contraseña viaja únicamente en el entorno del proceso hijo, nunca en la línea de comandos. Antes y después cuenta todas las tablas de la base real y comprueba que no cambiaron.
2. **Restaura ese volcado en una base temporal.** La base va dentro de un contenedor `postgres:16` desechable, con un puerto efímero en `127.0.0.1`. No se usa el PostgreSQL de Windows, porque `becanexo_app` no puede crear bases.
3. **Limpia la base temporal.** Primero pasa la guarda `exigir_base_temporal`, que se niega si la conexión no es la de ese contenedor: host `127.0.0.1`, su puerto, base `copia_demo`, usuario `copia` y una marca con el sello de la ejecución, que la base real no tiene.
4. **Conserva solo las 3 cuentas**, con sus perfiles, favoritos y avisos:
   - el postulante (`--postulante`);
   - el administrador principal (`--admin`);
   - el administrador adicional, que se detecta si hay exactamente uno; si no, se indica con `--tercera-cuenta`.

   Las claves foráneas hacia `MAE_USUARIO` se descubren en `pg_constraint`; no hay ninguna lista de tablas escrita a mano:
   - **`usuario_id` o `user_id`:** la fila pertenece a la cuenta y se borra, junto con sus dependientes (por ejemplo, formaciones y entregas), también descubiertos.
   - **Cualquier otra columna** (`actor_id`, `solicitado_por_id`): la fila se conserva. Pasa a NULL si la columna lo admite; si no, se reasigna al administrador principal.
   - **Siempre se vacían** las sesiones (`django_session`) y la cola de entregas de correo (`TRA_ENTREGA_CORREO`).
5. **Verifica la limpieza:**
   - quedan exactamente las 3 cuentas;
   - ninguna clave foránea queda colgante;
   - se comparan los conteos por tabla y se listan las tablas que cambiaron;
   - el volcado final, convertido a texto en memoria, no contiene ningún correo ni nombre de las cuentas eliminadas. Solo se muestra cuántos términos se buscaron y cuántas coincidencias hubo.
6. **Escribe los archivos de salida** en `D:\Respaldos_BecaNexo\demo\` (fuera del repositorio):
   - `demo_<fecha UTC>.dump`;
   - `demo_<fecha UTC>.dump.sha256`, en formato de `sha256sum`;
   - `demo_<fecha UTC>.json`, con conteos y huellas, sin contraseñas.
7. **Destruye** el contenedor y el volcado intermedio de la base real, también si algo falla.

Se conservan sin cambios las convocatorias, instituciones, requisitos, catálogos, borradores del rastreo y los vectores, de los que depende «Becas similares». La copia de ensayo del 29/11/2026 tenía 62 vectores y 75 convocatorias (61 publicadas y 5 borradores). Esas cifras cambian con el catálogo.

## Uso

Con Docker Desktop en marcha, desde la raíz del repositorio en Windows:

```powershell
.\.venv\Scripts\python.exe deploy\copia-filtrada\crear_copia_demo.py --postulante <correo del postulante> --admin <correo del administrador principal> --tercera-cuenta demo-catalogo-administrador@example.com
```

Los correos se pasan como argumentos porque el repositorio es público y no deben quedar en el código. Conviene indicar siempre `--tercera-cuenta`: sin ella, el script solo elige el administrador adicional si hay exactamente uno más.

Al terminar, detén Docker Desktop (`docker desktop stop`). En este equipo, si Docker inicia contenedores ajenos con `restart=always` (`postgres_db`, `flask_crud` y `mysql_crud`), conviene detenerlos con `docker stop`, sin borrarlos, para dejar memoria.

Pruebas, sin base de datos ni Docker:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s deploy\copia-filtrada -p "test_*.py" -v
```

Las pruebas cubren:
- la guarda rechaza la base real, otro host, puerto, base o usuario, una base sin marca y una marca de otra ejecución;
- si la guarda falla, la limpieza no ejecuta nada;
- la clasificación de las claves foráneas;
- el orden de borrado, con los dependientes antes que el padre;
- el formato `.sha256` y el escaneo;
- el destino no puede estar dentro del repositorio.

## Restaurar (`deploy/restaurar-copia.sh`)

```sh
sh deploy/restaurar-copia.sh /ruta/demo_<fecha>.dump      # con demo_<fecha>.dump.sha256 al lado
```

El script:
1. Comprueba el SHA-256 antes de tocar nada; si no coincide, sale sin cambios.
2. Detiene la aplicación (no la base) y restaura con `pg_restore --clean --if-exists --no-owner --no-privileges` en el servicio `db`.
3. Vuelve a iniciar la aplicación, ejecuta `manage.py migrate --check` y muestra cuántos usuarios y convocatorias hay.

Sirve igual para la primera carga y para el «refresco final de datos». **Tras cada restauración, las cuentas vuelven a tener las contraseñas de la base local:** hay que cambiarlas otra vez en el servidor (ver el manual).

## Copia de ensayo del 29/11/2026 (`demo_20261129T022445Z`)

Cifras del catálogo de ese momento; cambian con cada copia.

- **Cuentas:** 3 conservadas (1 postulante y 2 administradores, con `--tercera-cuenta`) y 11 eliminadas. Escaneo: 18 términos buscados, 0 coincidencias. Ninguna clave foránea colgante.
- **Datos:** 75 convocatorias (70 validadas, 61 en el catálogo público y 5 borradores), 62 vectores, 0 sesiones y 0 entregas de correo.
- **Restauración en la pila local:** SHA-256 verificado, `migrate --check` correcto, prueba de humo «todo correcto» e inicio de sesión de las 3 cuentas a través del proxy. Memoria con el modelo cargado: unos 555 MiB en total, de los que 493 MiB son de la aplicación.
- **Base real:** idéntica antes y después.

## Ensayo del 28/11/2026 (Docker Desktop, Windows 11)

Cifras de ese día, que se conservan como registro.

- **Cuentas:** se conservaron 3 (1 postulante y 2 administradores) y se eliminaron 11, con sus dependientes:

  | Tabla | Filas borradas |
  |---|---|
  | `TRA_NOTIFICACION` | 51 |
  | `MAE_PERFIL` | 6 |
  | `MAE_FORMACION` | 7 |
  | `REL_PERFIL_AREA` | 5 |
  | `REL_PERFIL_IDIOMA` | 5 |
  | `REL_PERFIL_PAIS` | 5 |
  | `REL_FAVORITO` | 4 |
  | `CFG_PREFERENCIA` | 3 |
  | `django_session` | 3 |
  | `TRA_ENTREGA_CORREO` | 1 |

  No hubo que pasar ninguna fila a NULL ni reasignarla: ningún dato que se conserva tenía como autor a una cuenta eliminada. Se revisaron 86 claves foráneas, 11 de ellas hacia `MAE_USUARIO`, sin ninguna colgante.
- **Escaneo:** 18 términos buscados y 0 coincidencias.
- **Conteos:** 49 tablas físicas; 3102 filas antes y 3001 después. Las 45 tablas de modelos de Django tenían 3045 filas.
- **Repetibilidad:** dos ejecuciones seguidas dieron la misma huella de estructura y de conteos. El SHA-256 del volcado cambia porque `pg_dump` guarda la fecha.
- **Restauración en la pila local:**
  - 3 usuarios y 68 convocatorias;
  - el catálogo coincide con la base real: 4 por defecto, 21 en total y 16 cerradas;
  - «Becas similares» da los mismos ID;
  - roles, perfiles, favoritos y avisos de las 3 cuentas iguales a los de la base real;
  - 0 sesiones y 0 entregas.
- **Refresco:** una segunda restauración sobre la pila ya restaurada tardó 19 s y dio el mismo resultado.
- **Rechazo:** un volcado con un SHA-256 incorrecto se rechaza sin tocar la pila.
- **Prueba de humo:** todo correcto.
- **Base real:** idéntica antes y después en todas las ejecuciones.
