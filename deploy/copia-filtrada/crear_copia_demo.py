"""Copia filtrada de la base real para el demo (paso 14). Se ejecuta en el equipo Windows del proyecto, con Docker Desktop.

    .venv\\Scripts\\python.exe deploy\\copia-filtrada\\crear_copia_demo.py --postulante <correo> --admin <correo>
                                                                     [--tercera-cuenta <correo>] [--destino <carpeta>]

1. Lee la base real SOLO con pg_dump -Fc (la contraseña viaja únicamente en el entorno del proceso hijo).
2. Restaura ese volcado en una base TEMPORAL dentro de un contenedor postgres:16 desechable (puerto efímero en
   127.0.0.1). La base real nunca se modifica: la limpieza se niega a actuar sobre otra base (exigir_base_temporal).
3. Conserva el catálogo completo y solo 3 cuentas (postulante, administrador principal y un administrador adicional),
   con sus perfiles, favoritos y avisos. Las claves foráneas hacia MAE_USUARIO se descubren en pg_constraint:
   - columnas usuario_id/user_id: la fila pertenece a la cuenta y se borra (con sus dependientes, también descubiertos);
   - otras (actor_id, solicitado_por_id...): la fila se conserva; NULL si la columna lo admite, si no, se reasigna al
     administrador principal.
   Además se vacían las sesiones y la cola de entregas de correo.
4. Verifica: 3 usuarios, ninguna clave foránea colgante, conteos antes/después y 0 apariciones de los correos y nombres
   de las cuentas eliminadas en el volcado final (sin mostrarlos).
5. Escribe <destino>/demo_<fecha UTC>.dump, su .sha256 y un resumen .json; destruye el contenedor y el volcado intermedio.
Nada de esto se versiona: el destino por defecto es D:\\Respaldos_BecaNexo\\demo (fuera del repositorio).
"""
import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "backend"
PG_BIN = Path(os.environ.get("BECANEXO_PG_BIN", r"C:\Program Files\PostgreSQL\16\bin"))
DESTINO = Path(r"D:\Respaldos_BecaNexo\demo")
IMAGEN = "postgres:16"
BASE_TEMPORAL, USUARIO_TEMPORAL = "copia_demo", "copia"
TABLA_USUARIOS = "MAE_USUARIO"
COLUMNAS_PROPIEDAD = {"usuario_id", "user_id"}
VACIAR_SIEMPRE = ("django_session", "TRA_ENTREGA_CORREO")
ESQUEMA_MARCA = "copia_temporal"


class BaseNoTemporal(Exception):
    """La conexión no es la base temporal del contenedor: no se limpia nada."""


class ErrorCopia(Exception):
    pass


def q(nombre):
    return '"' + nombre.replace('"', '""') + '"'


# --- Guarda --------------------------------------------------------------------------------------------------------

def exigir_base_temporal(conn, sello, puerto):
    """Solo deja pasar la base del contenedor temporal de ESTA ejecución: 127.0.0.1, su puerto efímero, base y usuario
    temporales y la marca con el sello de la ejecución (que la base real no tiene)."""
    info = conn.info
    if info.host != "127.0.0.1" or int(info.port) != int(puerto):
        raise BaseNoTemporal(f"conexión a {info.host}:{info.port}, no al contenedor temporal (127.0.0.1:{puerto})")
    with conn.cursor() as cur:
        cur.execute("SELECT current_database(), current_user, to_regclass(%s) IS NOT NULL", [f"{ESQUEMA_MARCA}.marca"])
        base, usuario, hay_marca = cur.fetchone()
        if base != BASE_TEMPORAL or usuario != USUARIO_TEMPORAL:
            raise BaseNoTemporal(f"la base es {base!r} con el usuario {usuario!r}, no la temporal")
        if not hay_marca:
            raise BaseNoTemporal("falta la marca de la base temporal")
        cur.execute(f"SELECT sello FROM {ESQUEMA_MARCA}.marca")
        if cur.fetchall() != [(sello,)]:
            raise BaseNoTemporal("la marca no corresponde a esta ejecución")


# --- Esquema ---------------------------------------------------------------------------------------------------------

SQL_FKS = """
SELECT hija.relname, a.attname, NOT a.attnotnull, padre.relname, ap.attname
FROM pg_constraint c
JOIN pg_class hija ON hija.oid = c.conrelid
JOIN pg_class padre ON padre.oid = c.confrelid
JOIN pg_namespace n ON n.oid = hija.relnamespace AND n.nspname = 'public'
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
JOIN pg_attribute ap ON ap.attrelid = c.confrelid AND ap.attnum = c.confkey[1]
WHERE c.contype = 'f' AND array_length(c.conkey, 1) = 1
ORDER BY 4, 1, 2
"""


def descubrir_fks(cur):
    cur.execute("SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace "
                "WHERE n.nspname = 'public' AND c.contype = 'f' AND array_length(c.conkey, 1) <> 1")
    if cur.fetchone()[0]:
        raise ErrorCopia("hay claves foráneas de varias columnas; el script no las contempla")
    cur.execute(SQL_FKS)
    return [dict(hija=h, columna=c, nula=n, padre=p, columna_padre=cp) for h, c, n, p, cp in cur.fetchall()]


def clasificar(fk):
    """Qué hacer con las filas que apuntan a una cuenta eliminada a través de esta clave foránea."""
    if fk["columna"] in COLUMNAS_PROPIEDAD:
        return "borrar"
    return "null" if fk["nula"] else "reasignar"


def tablas_publicas(cur):
    cur.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') ORDER BY 1")
    return [r[0] for r in cur.fetchall()]


def contar(cur):
    conteos = {}
    for tabla in tablas_publicas(cur):
        cur.execute(f"SELECT count(*) FROM {q(tabla)}")
        conteos[tabla] = cur.fetchone()[0]
    return conteos


def huella_estructura(cur):
    cur.execute("SELECT table_name, column_name, data_type, is_nullable FROM information_schema.columns "
                "WHERE table_schema = 'public' ORDER BY 1, 2")
    return hashlib.sha256(json.dumps(cur.fetchall()).encode()).hexdigest()


def huella_conteos(conteos):
    return hashlib.sha256(json.dumps(conteos, sort_keys=True).encode()).hexdigest()


# --- Limpieza --------------------------------------------------------------------------------------------------------

def borrar(cur, tabla, donde, params, fks, registro, profundidad=0):
    """Borra las filas de `tabla` que cumplen `donde`, antes sus dependientes (descubiertos), en orden correcto."""
    if profundidad > 12:
        raise ErrorCopia(f"dependencias demasiado profundas en {tabla}")
    for fk in [f for f in fks if f["padre"] == tabla]:
        sub = f'{q(fk["columna"])} IN (SELECT {q(fk["columna_padre"])} FROM {q(tabla)} WHERE {donde})'
        if fk["hija"] == tabla:  # autorreferencia
            if not fk["nula"]:
                raise ErrorCopia(f"autorreferencia obligatoria en {tabla}.{fk['columna']}")
            cur.execute(f'UPDATE {q(tabla)} SET {q(fk["columna"])} = NULL WHERE {sub}', params)
            continue
        borrar(cur, fk["hija"], sub, params, fks, registro, profundidad + 1)
    cur.execute(f"DELETE FROM {q(tabla)} WHERE {donde}", params)
    if cur.rowcount:
        registro[tabla] = registro.get(tabla, 0) + cur.rowcount


def limpiar(conn, sello, puerto, correos_conservar, correo_admin):
    """Deja solo las cuentas de `correos_conservar`. Devuelve (resumen, términos a buscar en el volcado final)."""
    exigir_base_temporal(conn, sello, puerto)
    correos = sorted({c.strip().lower() for c in correos_conservar})
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(f"SELECT id, lower(email), rol FROM {q(TABLA_USUARIOS)} WHERE lower(email) = ANY(%s)", [correos])
        conservar = cur.fetchall()
        if len(conservar) != len(correos):
            raise ErrorCopia("no se encontraron las 3 cuentas en la copia")
        ids = [r[0] for r in conservar]
        admin_id = next(r[0] for r in conservar if r[1] == correo_admin.strip().lower())
        cur.execute(f"SELECT email, nombre FROM {q(TABLA_USUARIOS)} WHERE id <> ALL(%s)", [ids])
        eliminadas = cur.fetchall()
        terminos = sorted({t.strip().lower() for fila in eliminadas for t in fila if t and len(t.strip()) >= 4})

        fks = descubrir_fks(cur)
        a_usuarios = [f for f in fks if f["padre"] == TABLA_USUARIOS]
        tocadas = {}
        for fk in a_usuarios:
            accion = clasificar(fk)
            if accion == "borrar":
                continue
            valor = None if accion == "null" else admin_id
            cur.execute(f'UPDATE {q(fk["hija"])} SET {q(fk["columna"])} = %s WHERE {q(fk["columna"])} <> ALL(%s)', [valor, ids])
            tocadas[f'{fk["hija"]}.{fk["columna"]}'] = {"accion": accion, "filas": cur.rowcount}
        borradas = {}
        for tabla in VACIAR_SIEMPRE:
            borrar(cur, tabla, "TRUE", [], fks, borradas)
        borrar(cur, TABLA_USUARIOS, '"id" <> ALL(%s)', [ids], fks, borradas)

        cur.execute(f"SELECT lower(email), rol FROM {q(TABLA_USUARIOS)} ORDER BY id")
        quedan = cur.fetchall()
        if sorted(c for c, _ in quedan) != correos:
            raise ErrorCopia("tras la limpieza no quedan exactamente las 3 cuentas")
        colgantes = {}
        for fk in fks:
            cur.execute(f'SELECT count(*) FROM {q(fk["hija"])} h WHERE h.{q(fk["columna"])} IS NOT NULL AND NOT EXISTS '
                        f'(SELECT 1 FROM {q(fk["padre"])} p WHERE p.{q(fk["columna_padre"])} = h.{q(fk["columna"])})')
            n = cur.fetchone()[0]
            if n:
                colgantes[f'{fk["hija"]}.{fk["columna"]}'] = n
        if colgantes:
            raise ErrorCopia(f"claves foráneas colgantes: {colgantes}")
    resumen = {"cuentas_conservadas": quedan, "cuentas_eliminadas": len(eliminadas), "fks_hacia_usuarios": len(a_usuarios),
               "fks_revisadas": len(fks), "filas_borradas_por_tabla": borradas,
               "filas_null_o_reasignadas": {k: v for k, v in tocadas.items() if v["filas"]}, "fks_colgantes": 0}
    return resumen, terminos


def contar_coincidencias(texto, terminos):
    texto = texto.lower()
    return sum(texto.count(t) for t in terminos)


# --- Archivos ------------------------------------------------------------------------------------------------------------

def sha256_archivo(ruta):
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def escribir_sha256(ruta):
    """Formato de sha256sum («<hash>  <nombre>»), verificable con `sha256sum -c` o deploy/restaurar-copia.sh."""
    digest = sha256_archivo(ruta)
    Path(str(ruta) + ".sha256").write_text(f"{digest}  {Path(ruta).name}\n", encoding="ascii", newline="\n")
    return digest


# --- Base real (solo lectura) y contenedor temporal ----------------------------------------------------------------

def credenciales_reales():
    sys.path.insert(0, str(BACKEND))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.conf import settings
    db = settings.DATABASES["default"]
    return {"host": db.get("HOST") or "localhost", "port": int(db.get("PORT") or 5432), "dbname": db["NAME"],
            "user": db["USER"], "password": db["PASSWORD"]}


def leer_real(cred, funcion):
    import psycopg
    with psycopg.connect(**cred, connect_timeout=5) as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            resultado = funcion(cur)
        conn.rollback()
    return resultado


def ejecutar(args, entorno=None, entrada=None, texto=True):
    r = subprocess.run(args, env=entorno, input=entrada, capture_output=True, text=texto,
                       **({"encoding": "utf-8", "errors": "replace"} if texto else {}))
    if r.returncode != 0:
        err = r.stderr if texto else r.stderr.decode("utf-8", "replace")
        raise ErrorCopia(f"falló {Path(args[0]).name} {args[1] if len(args) > 1 else ''}: {err.strip()[-600:]}")
    return r.stdout


def esperar_contenedor(nombre, limite=90):
    fin = time.monotonic() + limite
    while time.monotonic() < fin:
        r = subprocess.run(["docker", "exec", nombre, "pg_isready", "-h", "127.0.0.1", "-U", USUARIO_TEMPORAL, "-d", BASE_TEMPORAL],
                           capture_output=True)
        if r.returncode == 0:
            return
        time.sleep(1)
    raise ErrorCopia("el contenedor temporal de PostgreSQL no respondió a tiempo")


def main(argv=None):
    p = argparse.ArgumentParser(description="Copia filtrada de la base real para el demo (3 cuentas + catálogo).")
    p.add_argument("--postulante", required=True, help="correo de la cuenta postulante que se conserva")
    p.add_argument("--admin", required=True, help="correo del administrador principal (recibe las reasignaciones)")
    p.add_argument("--tercera-cuenta", help="correo del administrador adicional (obligatorio si no hay exactamente uno)")
    p.add_argument("--destino", default=str(DESTINO), help="carpeta privada de salida, fuera del repositorio")
    a = p.parse_args(argv)
    destino = Path(a.destino).resolve()
    if RAIZ.resolve() in destino.parents or destino == RAIZ.resolve():
        raise SystemExit("El destino no puede estar dentro del repositorio.")
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        raise SystemExit("Docker no está en ejecución: inicia Docker Desktop y vuelve a intentarlo.")

    cred = credenciales_reales()
    postulante, admin = a.postulante.strip().lower(), a.admin.strip().lower()

    def cuentas(cur):
        cur.execute(f"SELECT lower(email), rol FROM {q(TABLA_USUARIOS)}")
        return dict(cur.fetchall())
    roles = leer_real(cred, cuentas)
    if roles.get(postulante) != "postulante":
        raise SystemExit("La cuenta --postulante no existe o no es postulante.")
    if roles.get(admin) != "administrador":
        raise SystemExit("La cuenta --admin no existe o no es administrador.")
    if a.tercera_cuenta:
        tercera = a.tercera_cuenta.strip().lower()
        if roles.get(tercera) != "administrador" or tercera == admin:
            raise SystemExit("La --tercera-cuenta no existe, no es administrador o coincide con --admin.")
    else:
        otros = sorted(c for c, r in roles.items() if r == "administrador" and c != admin)
        if len(otros) != 1:
            raise SystemExit(f"Hay {len(otros)} administradores además de --admin: indica cuál conservar con --tercera-cuenta "
                             f"({', '.join(otros) or 'ninguno'}).")
        tercera = otros[0]
    conservar = [postulante, admin, tercera]

    sello = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destino.mkdir(parents=True, exist_ok=True)
    temporal = destino / f"_intermedio_{sello}"
    temporal.mkdir()
    nombre = f"becanexo-copia-temporal-{sello.lower()}"
    clave = secrets.token_urlsafe(24)
    print(f"[copia] {sello} · cuentas que se conservan: {', '.join(conservar)}")
    try:
        antes_real = leer_real(cred, contar)
        print(f"[copia] base real: {len(antes_real)} tablas, {sum(antes_real.values())} filas (solo lectura)")
        intermedio = temporal / "real.dump"
        entorno = {**os.environ, "PGPASSWORD": cred["password"], "PGCONNECT_TIMEOUT": "5"}
        ejecutar([str(PG_BIN / "pg_dump.exe"), "--format=custom", "--no-owner", "--no-acl", "--host", cred["host"],
                  "--port", str(cred["port"]), "--username", cred["user"], "--file", str(intermedio), cred["dbname"]], entorno)
        print(f"[copia] pg_dump de la base real: {intermedio.stat().st_size} bytes (intermedio, se borrará)")

        ejecutar(["docker", "run", "-d", "--rm", "--name", nombre, "--label", "becanexo.copia-temporal=1",
                  "-e", "POSTGRES_PASSWORD", "-e", f"POSTGRES_USER={USUARIO_TEMPORAL}", "-e", f"POSTGRES_DB={BASE_TEMPORAL}",
                  "-p", "127.0.0.1::5432", IMAGEN], {**os.environ, "POSTGRES_PASSWORD": clave})
        esperar_contenedor(nombre)
        puerto = int(ejecutar(["docker", "port", nombre, "5432/tcp"]).strip().splitlines()[0].rsplit(":", 1)[1])
        ejecutar(["docker", "cp", str(intermedio), f"{nombre}:/tmp/real.dump"])
        ejecutar(["docker", "exec", nombre, "pg_restore", "-U", USUARIO_TEMPORAL, "-d", BASE_TEMPORAL, "--no-owner",
                  "--no-privileges", "--exit-on-error", "/tmp/real.dump"])
        ejecutar(["docker", "exec", nombre, "rm", "-f", "/tmp/real.dump"])
        print(f"[copia] restaurada en el contenedor temporal {nombre} (127.0.0.1:{puerto})")

        import psycopg
        with psycopg.connect(host="127.0.0.1", port=puerto, dbname=BASE_TEMPORAL, user=USUARIO_TEMPORAL, password=clave,
                             connect_timeout=5) as conn:
            with conn.transaction(), conn.cursor() as cur:
                cur.execute(f"CREATE SCHEMA {ESQUEMA_MARCA}")
                cur.execute(f"CREATE TABLE {ESQUEMA_MARCA}.marca (sello text NOT NULL)")
                cur.execute(f"INSERT INTO {ESQUEMA_MARCA}.marca VALUES (%s)", [sello])
            with conn.cursor() as cur:
                antes = contar(cur)
            conn.commit()
            if antes != antes_real:
                raise ErrorCopia("la copia restaurada no coincide con la base real")
            resumen, terminos = limpiar(conn, sello, puerto, conservar, admin)
            with conn.cursor() as cur:
                despues = contar(cur)
                estructura = huella_estructura(cur)
                cur.execute(f"DROP SCHEMA {ESQUEMA_MARCA} CASCADE")
            conn.commit()

        final_cont = "/tmp/demo.dump"
        ejecutar(["docker", "exec", nombre, "pg_dump", "-U", USUARIO_TEMPORAL, "-d", BASE_TEMPORAL, "--format=custom",
                  "--no-owner", "--no-acl", "--file", final_cont])
        texto = ejecutar(["docker", "exec", nombre, "pg_restore", "--file", "-", final_cont], texto=False).decode("utf-8", "replace")
        coincidencias = contar_coincidencias(texto, terminos)
        hay_marca = ESQUEMA_MARCA in texto
        del texto
        if coincidencias or hay_marca:
            raise ErrorCopia(f"el volcado final contiene {coincidencias} coincidencias de cuentas eliminadas"
                             + (" y la marca temporal" if hay_marca else ""))
        salida = destino / f"demo_{sello}.dump"
        ejecutar(["docker", "cp", f"{nombre}:{final_cont}", str(salida)])
        digest = escribir_sha256(salida)

        cambiadas = {t: [antes[t], despues[t]] for t in despues if antes.get(t) != despues[t]}
        informe = {"sello": sello, "volcado": str(salida), "bytes": salida.stat().st_size, "sha256": digest,
                   "tablas": len(despues), "filas_antes": sum(antes.values()), "filas_despues": sum(despues.values()),
                   "tablas_que_cambiaron": cambiadas, "limpieza": {k: v for k, v in resumen.items() if k != "cuentas_conservadas"},
                   "cuentas_conservadas": [{"correo": c, "rol": r} for c, r in resumen["cuentas_conservadas"]],
                   "escaneo": {"terminos_buscados": len(terminos), "coincidencias": coincidencias},
                   "huella_estructura": estructura, "huella_conteos": huella_conteos(despues), "conteos_finales": despues}
    finally:
        subprocess.run(["docker", "rm", "-f", nombre], capture_output=True)
        shutil.rmtree(temporal, ignore_errors=True)

    despues_real = leer_real(cred, contar)
    informe["base_real_identica"] = despues_real == antes_real
    if despues_real != antes_real:
        informe["base_real_cambios"] = {t: [antes_real.get(t), despues_real.get(t)] for t in set(antes_real) | set(despues_real)
                                        if antes_real.get(t) != despues_real.get(t)}
    Path(str(salida).replace(".dump", ".json")).write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in informe.items() if k != "conteos_finales"}, ensure_ascii=False, indent=1))
    print(f"[copia] listo: {salida} ({informe['bytes']} bytes) · SHA-256 {digest}")
    return informe


if __name__ == "__main__":
    try:
        main()
    except (ErrorCopia, BaseNoTemporal) as exc:
        raise SystemExit(f"[copia] ERROR: {exc}")
