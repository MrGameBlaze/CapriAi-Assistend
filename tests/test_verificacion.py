"""Pruebas del detector de acciones prometidas y no hechas. python -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from herramientas.verificacion import promete_accion  # noqa: E402


class Promesas(unittest.TestCase):
    def test_promesas_sin_accion(self):
        for t in ["Buscando a ese tal Prince Launcher por el sistema, a ver dónde se escondió.",
                  "Abriendo YouTube.", "Voy a abrir el bloc de notas", "Cerrando el juego, un segundo.",
                  "Ya lo abrí.", "Ahora busco eso por ti"]:
            self.assertTrue(promete_accion(t), t)

    def test_respuestas_normales_no(self):
        for t in ["No lo encontré en el equipo. ¿Me dices la ruta?", "Puedo abrir programas y sitios.",
                  "¿Veadó Tube? ¿Querías abrir YouTube?", "Hecho.", "", None,
                  "Se cortó a mitad, ¿qué querías decir?"]:
            self.assertFalse(promete_accion(t), t)


if __name__ == "__main__":
    unittest.main()
