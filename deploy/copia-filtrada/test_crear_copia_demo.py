"""Pruebas de la copia filtrada (sin base de datos ni Docker).

    .venv\\Scripts\\python.exe -m unittest discover -s deploy\\copia-filtrada -p "test_*.py" -v
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location("crear_copia_demo", Path(__file__).with_name("crear_copia_demo.py"))
copia = importlib.util.module_from_spec(spec)
spec.loader.exec_module(copia)

SELLO, PUERTO = "20261128T120000Z", 54321


class CursorFalso:
    def __init__(self, conn):
        self.conn = conn
        self._ultimo = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.conn.sentencias.append(sql)
        self._ultimo = sql

    def fetchone(self):
        if "current_database()" in self._ultimo:
            return (self.conn.base, self.conn.usuario, self.conn.marca is not None)
        raise AssertionError("consulta inesperada: " + self._ultimo)

    def fetchall(self):
        return [(self.conn.marca,)] if self.conn.marca is not None else []


class ConexionFalsa:
    def __init__(self, host="127.0.0.1", port=PUERTO, base="copia_demo", usuario="copia", marca=SELLO):
        self.info = SimpleNamespace(host=host, port=port)
        self.base, self.usuario, self.marca = base, usuario, marca
        self.sentencias = []

    def cursor(self):
        return CursorFalso(self)

    def transaction(self):
        raise AssertionError("no debe abrir una transacción de limpieza")


class GuardaTests(unittest.TestCase):
    def test_acepta_solo_la_base_temporal_de_esta_ejecucion(self):
        copia.exigir_base_temporal(ConexionFalsa(), SELLO, PUERTO)

    def test_rechaza_la_base_real_y_cualquier_otra(self):
        casos = {
            "base real (becanexo_db en el puerto de Windows)": ConexionFalsa(port=5432, base="becanexo_db", usuario="becanexo_app", marca=None),
            "otro host": ConexionFalsa(host="10.0.0.5"),
            "otro puerto": ConexionFalsa(port=5432),
            "otra base en el puerto temporal": ConexionFalsa(base="becanexo_db"),
            "otro usuario": ConexionFalsa(usuario="becanexo_app"),
            "sin marca": ConexionFalsa(marca=None),
            "marca de otra ejecución": ConexionFalsa(marca="20250101T000000Z"),
        }
        for nombre, conn in casos.items():
            with self.subTest(nombre), self.assertRaises(copia.BaseNoTemporal):
                copia.exigir_base_temporal(conn, SELLO, PUERTO)

    def test_limpiar_no_ejecuta_nada_si_la_guarda_falla(self):
        conn = ConexionFalsa(port=5432, base="becanexo_db", usuario="becanexo_app", marca=None)
        with self.assertRaises(copia.BaseNoTemporal):
            copia.limpiar(conn, SELLO, PUERTO, ["a@example.com", "b@example.com", "c@example.com"], "b@example.com")
        self.assertEqual(conn.sentencias, [])  # ni siquiera consulta: el host/puerto ya no coinciden
        conn = ConexionFalsa(marca=None)
        with self.assertRaises(copia.BaseNoTemporal):
            copia.limpiar(conn, SELLO, PUERTO, ["a@example.com", "b@example.com", "c@example.com"], "b@example.com")
        self.assertFalse([s for s in conn.sentencias if s.lstrip().upper().startswith(("DELETE", "UPDATE", "TRUNCATE", "DROP"))])


class ClasificacionTests(unittest.TestCase):
    def test_propiedad_se_borra_y_autoria_se_conserva(self):
        fk = lambda columna, nula: {"hija": "T", "columna": columna, "nula": nula, "padre": "MAE_USUARIO", "columna_padre": "id"}
        self.assertEqual(copia.clasificar(fk("usuario_id", False)), "borrar")
        self.assertEqual(copia.clasificar(fk("user_id", False)), "borrar")
        self.assertEqual(copia.clasificar(fk("solicitado_por_id", True)), "null")
        self.assertEqual(copia.clasificar(fk("actor_id", False)), "reasignar")


class BorradoOrdenadoTests(unittest.TestCase):
    def test_borra_dependientes_antes_que_el_padre(self):
        fks = [{"hija": "MAE_PERFIL", "columna": "usuario_id", "nula": False, "padre": "MAE_USUARIO", "columna_padre": "id"},
               {"hija": "MAE_FORMACION", "columna": "perfil_id", "nula": False, "padre": "MAE_PERFIL", "columna_padre": "id"},
               {"hija": "AUD_REV", "columna": "sustituye_id", "nula": True, "padre": "AUD_REV", "columna_padre": "id"}]
        hechas = []
        cur = SimpleNamespace(rowcount=1, execute=lambda sql, params=None: hechas.append(sql.split(" WHERE")[0]))
        registro = {}
        copia.borrar(cur, "MAE_USUARIO", '"id" <> ALL(%s)', [[1]], fks, registro)
        self.assertEqual(hechas, ['DELETE FROM "MAE_FORMACION"', 'DELETE FROM "MAE_PERFIL"', 'DELETE FROM "MAE_USUARIO"'])
        self.assertEqual(registro, {"MAE_FORMACION": 1, "MAE_PERFIL": 1, "MAE_USUARIO": 1})


class ArchivosTests(unittest.TestCase):
    def test_sha256_en_formato_sha256sum_y_escaneo(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "demo_x.dump"
            ruta.write_bytes(b"contenido")
            digest = copia.escribir_sha256(ruta)
            self.assertEqual((Path(d) / "demo_x.dump.sha256").read_text(encoding="ascii"), f"{digest}  demo_x.dump\n")
        self.assertEqual(copia.contar_coincidencias("Fila de Ana@Example.com y ana@example.com", ["ana@example.com"]), 2)
        self.assertEqual(copia.contar_coincidencias("sin datos", ["ana@example.com"]), 0)

    def test_el_destino_no_puede_estar_en_el_repositorio(self):
        with self.assertRaises(SystemExit) as ctx:
            copia.main(["--postulante", "a@example.com", "--admin", "b@example.com", "--destino", str(copia.RAIZ / "deploy")])
        self.assertIn("repositorio", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
