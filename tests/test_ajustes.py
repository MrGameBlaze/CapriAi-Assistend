"""Pruebas de ajustes.py. Ejecutar: python -m unittest discover tests"""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import dotenv  # noqa: F401
except ImportError:
    m = types.ModuleType("dotenv")
    m.load_dotenv = lambda *a, **k: None
    sys.modules["dotenv"] = m

import ajustes  # noqa: E402


class Lectura(unittest.TestCase):
    def test_valores_por_defecto(self):
        a = ajustes.leer({})
        self.assertEqual(a.salida_llamada, "CABLE Input")
        self.assertEqual(a.entrada, "")
        self.assertFalse(a.llamada)
        self.assertTrue(a.avatar)
        self.assertEqual(a.silencio_fin, 0.7)
        self.assertEqual(a.avatar_alto, 260)

    def test_nombres_antiguos_siguen_funcionando(self):
        a = ajustes.leer({"JARVIS_ENTRADA": "Jack Mic", "JARVIS_SALIDA": "CABLE In", "JARVIS_LLAMADA": "1"})
        self.assertEqual((a.entrada, a.salida_llamada, a.llamada), ("Jack Mic", "CABLE In", True))

    def test_el_nombre_nuevo_manda_sobre_el_antiguo(self):
        a = ajustes.leer({"CAPRI_ENTRADA": "Nuevo", "JARVIS_ENTRADA": "Viejo"})
        self.assertEqual(a.entrada, "Nuevo")

    def test_valor_vacio_cuenta_como_no_puesto(self):
        a = ajustes.leer({"CAPRI_SALIDA": "  ", "CAPRI_SILENCIO_FIN": ""})
        self.assertEqual(a.salida_llamada, "CABLE Input")
        self.assertEqual(a.silencio_fin, 0.7)

    def test_avatar_con_un_valor_antiguo_con_ruta_sigue_encendido(self):
        # Un .env anterior tenía JARVIS_AVATAR=avatar.png: no debe apagarlo ni dar error
        self.assertTrue(ajustes.leer({"JARVIS_AVATAR": "avatar.png"}).avatar)
        self.assertFalse(ajustes.leer({"CAPRI_AVATAR": "0"}).avatar)

    def test_numero_con_coma(self):
        self.assertEqual(ajustes.leer({"CAPRI_SILENCIO_FIN": "0,5"}).silencio_fin, 0.5)

    def test_numero_invalido_da_error_claro(self):
        with self.assertRaises(ajustes.AjusteInvalido) as cm:
            ajustes.leer({"CAPRI_SILENCIO_FIN": "rapido"})
        self.assertIn("CAPRI_SILENCIO_FIN", str(cm.exception))

    def test_respaldo_se_separa_por_comas(self):
        a = ajustes.leer({"OPENROUTER_RESPALDO": "a/b, c/d ,"})
        self.assertEqual(a.ia_respaldo, ("a/b", "c/d"))


class Problemas(unittest.TestCase):
    def test_faltan_modelo_y_clave(self):
        p = ajustes.problemas(ajustes.leer({}))
        self.assertEqual(len(p), 2)

    def test_todo_correcto(self):
        a = ajustes.leer({"OPENROUTER_MODEL": "x/y", "OPENROUTER_API_KEY": "k"})
        self.assertEqual(ajustes.problemas(a), [])

    def test_umbrales_incoherentes(self):
        a = ajustes.leer({"OPENROUTER_MODEL": "x", "OPENROUTER_API_KEY": "k",
                          "CAPRI_UMBRAL_MIN": "0.1", "CAPRI_UMBRAL_MAX": "0.05"})
        self.assertEqual(len(ajustes.problemas(a)), 1)


if __name__ == "__main__":
    unittest.main()
