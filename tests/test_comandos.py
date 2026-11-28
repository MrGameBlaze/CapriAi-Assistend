"""Pruebas de lo crítico: órdenes de modo y apagado. Ejecutar: python -m unittest discover tests"""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import dotenv  # noqa: F401
except ImportError:  # permite probar sin el entorno completo
    m = types.ModuleType("dotenv")
    m.load_dotenv = lambda *a, **k: None
    sys.modules["dotenv"] = m

from core import config  # noqa: E402
from core.apagado import es_apagado  # noqa: E402


class OrdenesDeModo(unittest.TestCase):
    def test_entrar_a_la_llamada(self):
        for t in ["Capri, pásate a la llamada", "capri habla por discord", "Kapri entra a la llamada",
                  "activa el modo llamada", "oye Capri, únete a la llamada"]:
            self.assertEqual(config.orden_de_modo(t), "llamada", t)

    def test_volver_a_la_pc(self):
        for t in ["Capri, sal de la llamada", "vuelve a la PC", "Capri regresa conmigo",
                  "activa el modo normal", "deja la llamada"]:
            self.assertEqual(config.orden_de_modo(t), "pc", t)

    def test_frases_normales_no_cambian_de_modo(self):
        for t in ["abre youtube", "¿qué hora es?", "pásate la receta de la llamada de ayer",
                  "dile a Capri que hable por la llamada con mi amigo"]:
            self.assertIsNone(config.orden_de_modo(t), t)


class Apagado(unittest.TestCase):
    def test_apagan(self):
        for t in ["Capri, apágate", "hasta luego, Capri", "salte Capri", "apaga a Capri"]:
            self.assertTrue(es_apagado(t), t)

    def test_frases_encadenadas_del_log(self):
        for t in ["No Capri ya te puedes ir apagate", "No, Capri, ya te puedes ir, apágate",
                  "ya te puedes ir", "puedes irte", "adiós, apágate"]:
            self.assertTrue(es_apagado(t), t)

    def test_negaciones_no_apagan(self):
        for t in ["no te apagues", "no te puedes ir", "no apagues a Capri todavía", "Capri no te vayas"]:
            self.assertFalse(es_apagado(t), t)

    def test_no_apagan(self):
        for t in ["apaga la música", "apaga el volumen", "hasta luego amigo", "abre el bloc de notas"]:
            self.assertFalse(es_apagado(t), t)


if __name__ == "__main__":
    unittest.main()
