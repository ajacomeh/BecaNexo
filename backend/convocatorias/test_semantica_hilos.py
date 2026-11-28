"""Carga del modelo local con varios hilos (gunicorn gthread): una sola carga y una sola sesión compartida."""
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from . import semantica


class CargaConcurrenteTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        raiz = Path(self.temp.name)
        (raiz / "onnx").mkdir()
        (raiz / "onnx" / "model_quint8_avx2.onnx").write_bytes(b"falso")
        (raiz / "tokenizer.json").write_text("{}", encoding="utf-8")
        self.raiz = str(raiz)
        semantica._modelo.cache_clear()
        self.addCleanup(semantica._modelo.cache_clear)

    def test_varios_hilos_a_la_vez_cargan_el_modelo_una_sola_vez(self):
        def sesion_lenta(*args, **kwargs):
            time.sleep(0.2)  # ventana amplia para que todos los hilos lleguen durante la carga
            s = MagicMock()
            s.get_providers.return_value = ["CPUExecutionProvider"]
            return s

        inicio = threading.Barrier(8)
        resultados = []

        def pedir():
            inicio.wait()
            resultados.append(semantica._modelo())

        with override_settings(SEMANTIC_MODEL_DIR=self.raiz), \
                patch("onnxruntime.InferenceSession", side_effect=sesion_lenta) as sesion, \
                patch("tokenizers.Tokenizer.from_file", return_value=MagicMock()):
            hilos = [threading.Thread(target=pedir) for _ in range(8)]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join(10)
        self.assertEqual(sesion.call_count, 1)
        self.assertEqual(len(resultados), 8)
        self.assertEqual(len({id(r) for r in resultados}), 1)  # todos comparten la misma sesión y tokenizer

    def test_un_fallo_de_carga_no_queda_en_cache(self):
        with override_settings(SEMANTIC_MODEL_DIR=str(Path(self.raiz) / "no-existe")):
            with self.assertRaises(semantica.ModeloNoDisponible):
                semantica._modelo()
        with override_settings(SEMANTIC_MODEL_DIR=self.raiz), \
                patch("onnxruntime.InferenceSession") as sesion, patch("tokenizers.Tokenizer.from_file", return_value=MagicMock()):
            sesion.return_value.get_providers.return_value = ["CPUExecutionProvider"]
            self.assertIs(semantica._modelo()[0], sesion.return_value)
