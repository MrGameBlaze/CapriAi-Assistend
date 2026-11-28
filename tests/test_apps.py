"""Pruebas del recorrido limitado de abrir_app. python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from acciones import apps  # noqa: E402


class Recorrido(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        for ruta in ["a.lnk", "sub/b.lnk", "sub/hondo/c.lnk", "sub/hondo/mas/d.lnk"]:
            destino = os.path.join(self.base, *ruta.split("/"))
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            open(destino, "w").close()

    def hallados(self, profundidad):
        return sorted(a for _, archivos in apps._recorrer(self.base, profundidad) for a in archivos)

    def test_profundidad_2_llega_a_una_subcarpeta(self):
        self.assertEqual(self.hallados(2), ["a.lnk", "b.lnk"])

    def test_profundidad_4_llega_mas_hondo(self):
        self.assertEqual(self.hallados(4), ["a.lnk", "b.lnk", "c.lnk", "d.lnk"])

    def test_profundidad_1_solo_la_carpeta(self):
        self.assertEqual(self.hallados(1), ["a.lnk"])


if __name__ == "__main__":
    unittest.main()
