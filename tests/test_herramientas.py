"""Pruebas del registro, las políticas por modo y el despachador. python -m unittest discover tests"""
import logging
import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.disable(logging.CRITICAL)  # los tests provocan errores a propósito

from herramientas import politicas  # noqa: E402
from herramientas.despachador import Despachador  # noqa: E402
from herramientas.registro import Registro  # noqa: E402


def esquema(nombre):
    return {"type": "function", "function": {"name": nombre, "description": "", "parameters": {
        "type": "object", "properties": {}}}}


def peticion(id_, nombre, args="{}"):
    return SimpleNamespace(id=id_, function=SimpleNamespace(name=nombre, arguments=args))


def registro_de_prueba(llamadas=None):
    r = Registro()
    llamadas = llamadas if llamadas is not None else []
    for nombre in ["hora_actual", "ver_llamada", "ver_pantalla", "abrir_app", "eliminar", "hacer_clic",
                   "escribir_texto", "recordar"]:
        r.registrar(nombre, lambda n=nombre, **kw: (llamadas.append(n), f"ok {n}")[1], esquema(nombre))
    return r


class Politicas(unittest.TestCase):
    def test_lista_cerrada_en_llamada(self):
        self.assertEqual(politicas.EN_LLAMADA, frozenset({"hora_actual", "ver_llamada"}))

    def test_herramienta_nueva_solo_nace_para_pc(self):
        self.assertEqual(politicas.modos_de("herramienta_nueva"), (politicas.PC,))


class Registro_(unittest.TestCase):
    def test_en_llamada_solo_las_permitidas(self):
        r = registro_de_prueba()
        self.assertEqual(sorted(r.nombres("llamada")), ["hora_actual", "ver_llamada"])
        self.assertEqual(len(r.esquemas("llamada")), 2)

    def test_en_pc_estan_todas(self):
        r = registro_de_prueba()
        self.assertEqual(len(r.nombres("pc")), 8)

    def test_peligrosas_no_estan_en_llamada(self):
        r = registro_de_prueba()
        for nombre in ["ver_pantalla", "abrir_app", "eliminar", "hacer_clic", "escribir_texto", "recordar"]:
            self.assertFalse(r.permitida(nombre, "llamada"), nombre)
            self.assertTrue(r.permitida(nombre, "pc"), nombre)

    def test_duplicada_da_error(self):
        r = registro_de_prueba()
        with self.assertRaises(ValueError):
            r.registrar("hora_actual", lambda: 1, esquema("hora_actual"))

    def test_esquema_con_otro_nombre_da_error(self):
        with self.assertRaises(ValueError):
            Registro().registrar("a", lambda: 1, esquema("b"))

    def test_desconocida_no_esta_permitida(self):
        self.assertFalse(registro_de_prueba().permitida("inventada", "pc"))


class DespachadorPruebas(unittest.TestCase):
    def crear(self, modo="pc"):
        self.llamadas = []
        self.pausas = []
        return Despachador(registro_de_prueba(self.llamadas), lambda: modo, pausa=self.pausas.append)

    def test_ejecuta_en_pc(self):
        d = self.crear("pc")
        self.assertEqual(d.ejecutar(peticion("1", "abrir_app", '{"nombre": "x"}')), "ok abrir_app")

    def test_bloquea_en_llamada_sin_ejecutar(self):
        d = self.crear("llamada")
        for nombre in ["abrir_app", "eliminar", "ver_pantalla", "hacer_clic", "recordar"]:
            self.assertEqual(d.ejecutar(peticion("1", nombre)), "Error: esa acción no está disponible.")
        self.assertEqual(self.llamadas, [])  # no se ejecutó nada

    def test_permite_las_de_llamada(self):
        d = self.crear("llamada")
        self.assertEqual(d.ejecutar(peticion("1", "hora_actual")), "ok hora_actual")
        self.assertEqual(d.ejecutar(peticion("2", "ver_llamada")), "ok ver_llamada")

    def test_herramienta_inexistente(self):
        self.assertEqual(self.crear().ejecutar(peticion("1", "inventada")), "Error: esa acción no está disponible.")

    def test_argumentos_rotos_devuelven_error_sin_romper(self):
        self.assertTrue(self.crear().ejecutar(peticion("1", "abrir_app", "{no es json")).startswith("Error"))

    def test_error_de_la_funcion_se_devuelve_como_texto(self):
        d = self.crear()
        d.registro.registrar("falla", lambda: 1 / 0, esquema("falla"))
        self.assertTrue(d.ejecutar(peticion("1", "falla")).startswith("Error"))

    def test_el_modo_se_consulta_en_cada_llamada(self):
        estado = ["pc"]
        d = Despachador(registro_de_prueba(), lambda: estado[0], pausa=lambda s: None)
        self.assertEqual(d.ejecutar(peticion("1", "abrir_app")), "ok abrir_app")
        estado[0] = "llamada"
        self.assertTrue(d.ejecutar(peticion("2", "abrir_app")).startswith("Error"))

    def test_ver_pantalla_va_despues_de_las_demas(self):
        d = self.crear("pc")
        res = d.ejecutar_todas([peticion("a", "ver_pantalla"), peticion("b", "abrir_app")])
        self.assertEqual(set(res), {"a", "b"})
        self.assertEqual(self.llamadas, ["abrir_app", "ver_pantalla"])
        self.assertEqual(self.pausas, [1.5])

    def test_clics_y_escritura_van_en_orden_con_pausas(self):
        d = self.crear("pc")
        d.ejecutar_todas([peticion("a", "abrir_app"), peticion("b", "hacer_clic"), peticion("c", "escribir_texto")])
        self.assertEqual(self.llamadas, ["abrir_app", "hacer_clic", "escribir_texto"])
        self.assertEqual(self.pausas, [1.5, 0.3, 0.3])

    def test_en_llamada_el_lote_tambien_se_filtra(self):
        d = self.crear("llamada")
        res = d.ejecutar_todas([peticion("a", "hora_actual"), peticion("b", "eliminar")])
        self.assertEqual(res["a"], "ok hora_actual")
        self.assertTrue(res["b"].startswith("Error"))
        self.assertEqual(self.llamadas, ["hora_actual"])


class OrdenesExplicitas(unittest.TestCase):
    def crear(self):
        self.llamadas = []
        return Despachador(registro_de_prueba(self.llamadas), lambda: "pc", pausa=lambda s: None)

    def test_recordar_sin_orden_se_bloquea(self):
        d = self.crear()
        d.nuevo_turno("Verificaba en el juego si había una pantalla, no le dices a salir")
        self.assertTrue(d.ejecutar(peticion("1", "recordar", '{"dato": "x"}')).startswith("Error"))
        self.assertEqual(self.llamadas, [])

    def test_recordar_con_orden_funciona(self):
        for frase in ["Capri, recuerda que me gusta el té", "anota que mañana tengo examen",
                      "acuérdate de mi cumpleaños", "no olvides que uso audífonos"]:
            d = self.crear()
            d.nuevo_turno(frase)
            self.assertEqual(d.ejecutar(peticion("1", "recordar", '{"dato": "x"}')), "ok recordar", frase)

    def test_olvidar_necesita_orden(self):
        r = registro_de_prueba()
        r.registrar("olvidar", lambda **kw: "ok olvidar", esquema("olvidar"))
        d = Despachador(r, lambda: "pc", pausa=lambda s: None)
        d.nuevo_turno("abre youtube")
        self.assertTrue(d.ejecutar(peticion("1", "olvidar")).startswith("Error"))
        d.nuevo_turno("olvida lo del café")
        self.assertEqual(d.ejecutar(peticion("2", "olvidar")), "ok olvidar")

    def test_otras_herramientas_no_exigen_orden(self):
        d = self.crear()
        d.nuevo_turno("")
        self.assertEqual(d.ejecutar(peticion("1", "abrir_app")), "ok abrir_app")


class ArgumentosInvalidos(unittest.TestCase):
    def test_nombre_de_parametro_equivocado_explica_los_correctos(self):
        r = Registro()
        def buscar(nombre, carpeta=""):
            return "no debería ejecutarse"
        r.registrar("buscar_archivos", buscar, {"type": "function", "function": {
            "name": "buscar_archivos", "description": "", "parameters": {
                "type": "object", "properties": {"nombre": {}, "carpeta": {}}, "required": ["nombre"]}}})
        d = Despachador(r, lambda: "pc", pausa=lambda s: None)
        res = d.ejecutar(peticion("1", "buscar_archivos", '{"carpeta": "escritorio", "name": "Forager"}'))
        self.assertIn("argumentos no válidos", res)
        self.assertIn("nombre (obligatorio)", res)
        self.assertIn("carpeta", res)

    def test_un_error_interno_no_se_confunde_con_argumentos(self):
        r = Registro()
        r.registrar("rota", lambda: [][1], esquema("rota"))
        d = Despachador(r, lambda: "pc", pausa=lambda s: None)
        self.assertNotIn("argumentos no válidos", d.ejecutar(peticion("1", "rota")))


class CatalogoReal(unittest.TestCase):
    """Solo se ejecuta si el entorno tiene las dependencias de las acciones (en tu PC sí)."""

    def test_el_catalogo_real_respeta_la_politica(self):
        try:
            from herramientas.catalogo import REGISTRO
        except ImportError as e:
            self.skipTest(f"faltan dependencias: {e}")
        self.assertEqual(set(REGISTRO.nombres("llamada")), set(politicas.EN_LLAMADA))
        self.assertGreater(len(REGISTRO.nombres("pc")), len(REGISTRO.nombres("llamada")))


if __name__ == "__main__":
    unittest.main()
