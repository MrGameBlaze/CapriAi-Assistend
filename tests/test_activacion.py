import unittest
from core.activacion import Activacion, normalizar


class Reloj:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


class TestActivacion(unittest.TestCase):
    def setUp(self):
        self.r = Reloj()
        self.a = Activacion(reloj=self.r, ventana_s=10)

    def test_dormida_ignora_charla(self):
        self.assertFalse(self.a.procesar("estoy hablando con mi mamá de la cena").atender)

    def test_hey_capri_con_orden(self):
        res = self.a.procesar("Hey, Capri, abre Brave")
        self.assertTrue(res.atender)
        self.assertEqual(res.texto, "abre Brave")

    def test_oye_capri_solo(self):
        res = self.a.procesar("Oye Capri")
        self.assertTrue(res.atender)
        self.assertEqual(res.texto, "")

    def test_variantes_de_whisper(self):
        for frase in ("hey kapri qué hora es", "oye Capry qué hora es", "ey cabri qué hora es"):
            self.assertTrue(self.a.procesar(frase).atender, frase)
            self.a.dormir()

    def test_ventana_y_expiracion(self):
        self.a.procesar("hey capri")
        self.r.t += 5
        self.assertTrue(self.a.procesar("ahora sube el volumen").atender)
        self.r.t += 11
        self.assertFalse(self.a.procesar("sube el volumen").atender)

    def test_nombre_lejos_no_activa(self):
        self.assertFalse(self.a.procesar("ayer le conté a mi hermano que capri es genial").atender)

    def test_cierre(self):
        self.a.procesar("hey capri")
        res = self.a.procesar("eso es todo gracias")
        self.assertEqual(res.motivo, "cierre")
        self.assertFalse(self.a.procesar("y qué más").atender)

    def test_no_se_oye_a_si_misma(self):
        self.a.procesar("hey capri")
        self.a.empezo_a_hablar()
        self.assertFalse(self.a.procesar("hey capri te escucho").atender)
        self.a.termino_de_hablar()
        self.assertFalse(self.a.procesar("hey capri").atender)  # enfriamiento
        self.r.t += 2
        self.assertTrue(self.a.procesar("sube el volumen").atender)  # ventana renovada

    def test_ventanas_separadas_por_fuente(self):
        self.a.procesar("hey capri", fuente="dueno")
        self.assertFalse(self.a.procesar("dime la hora", fuente="llamada").atender)

    def test_amigos_sin_ventana(self):
        a = Activacion(reloj=self.r, ventana_s=10, ventana_por_fuente={"llamada": 0}, enfriamiento_s=0)
        self.assertTrue(a.procesar("hey capri qué hora es", fuente="llamada").atender)
        a.empezo_a_hablar(); a.termino_de_hablar()
        self.assertFalse(a.procesar("y mañana qué día es", fuente="llamada").atender)

    def test_orden_antes_del_nombre(self):
        self.assertEqual(self.a.procesar("modo llamada Capri").texto, "modo llamada")

    def test_despedida_dormida_no_despierta(self):
        self.assertFalse(self.a.procesar("gracias capri").atender)

    def test_ventana_se_renueva_tras_hablar_lento(self):
        self.a.procesar("hey capri")
        self.r.t += 20                      # el LLM tardó mucho
        self.a.empezo_a_hablar(); self.a.termino_de_hablar()
        self.r.t += 3
        self.assertTrue(self.a.procesar("sube el volumen").atender)

    def test_desactivada(self):
        a = Activacion(habilitada=False, reloj=self.r)
        self.assertTrue(a.procesar("lo que sea").atender)

    def test_normalizar(self):
        self.assertEqual(normalizar("¡Oye, Cápri!"), "oye capri")


if __name__ == "__main__":
    unittest.main()