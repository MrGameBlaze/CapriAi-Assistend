"""Pruebas de la elección de ventanas a cerrar (sin tocar Windows). python -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from acciones.ventanas import elegir  # noqa: E402

PROPIO = 4242
VENTANAS = [
    (1, "Forager", 100, "forager.exe"),
    (2, "Blockbench", 101, "blockbench.exe"),
    (3, "Capri - PowerShell", 102, "windowsterminal.exe"),
    (4, "Program Manager", 103, "explorer.exe"),
    (5, "Navegador - Forager Wiki", 104, "chrome.exe"),
    (6, "Capri", PROPIO, "python.exe"),
]


class Eleccion(unittest.TestCase):
    def test_por_titulo_o_proceso(self):
        elegidas, _ = elegir(VENTANAS, "forager", PROPIO)
        self.assertEqual({v[0] for v in elegidas}, {1, 5})

    def test_por_nombre_de_proceso(self):
        elegidas, _ = elegir(VENTANAS, "blockbench.exe", PROPIO)
        self.assertEqual([v[0] for v in elegidas], [2])

    def test_sin_tildes_ni_mayusculas(self):
        self.assertEqual([v[0] for v in elegir(VENTANAS, "BLOCKBENCH", PROPIO)[0]], [2])

    def test_nunca_cierra_la_terminal_ni_a_si_misma(self):
        for nombre in ["powershell", "capri", "python", "terminal"]:
            elegidas, protegidas = elegir(VENTANAS, nombre, PROPIO)
            self.assertEqual(elegidas, [], nombre)
        self.assertTrue(elegir(VENTANAS, "powershell", PROPIO)[1])

    def test_no_cierra_el_escritorio_de_windows(self):
        self.assertEqual(elegir(VENTANAS, "program manager", PROPIO)[0], [])
        self.assertEqual(elegir(VENTANAS, "explorer", PROPIO)[0], [])

    def test_nombre_vacio_o_inexistente(self):
        self.assertEqual(elegir(VENTANAS, "", PROPIO), ([], []))
        self.assertEqual(elegir(VENTANAS, "noexiste", PROPIO), ([], []))


if __name__ == "__main__":
    unittest.main()
