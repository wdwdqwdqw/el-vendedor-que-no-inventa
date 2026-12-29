"""python -m unittest pruebas    No necesita modelo: siembra errores conocidos y mira si se frenan."""
import unittest

from agente import buscar, leer
from verificador import codigos, montos, revisar

DATOS = leer("ajuste")
LIBRES = [c for c, f in DATOS.items() if f["estado"] == "disponible"]
OCUPADOS = [c for c, f in DATOS.items() if f["estado"] != "disponible"]


class Lectura(unittest.TestCase):
    def test_montos_escritos_de_varias_formas(self):
        for texto in ("S/ 385,000", "385.000 soles", "S/385000", "385 mil soles"):
            self.assertEqual(montos(texto), {385000}, texto)

    def test_no_confunde_areas_ni_codigos_con_precios(self):
        self.assertEqual(montos("El A-1102 tiene 86 m2, piso 11 y 3 dormitorios"), set())
        self.assertEqual(codigos("el a301 está a 300 mil"), {"A-301"})


class ErroresSembrados(unittest.TestCase):
    """Cada departamento de la base pasa por las mismas preguntas, con y sin error."""

    def test_lo_correcto_pasa(self):
        for c, f in DATOS.items():
            r = f"El {c} cuesta S/ {f['precio_soles']:,}"
            r += " y está disponible." if c in LIBRES else f", pero ya está {f['estado']}."
            self.assertEqual(revisar(f"precio del {c}", r, DATOS), [], r)

    def test_precio_cambiado_se_frena(self):
        for c, f in DATOS.items():
            for cambio in (-10000, -100, 100, 25000):
                r = f"El {c} cuesta S/ {f['precio_soles'] + cambio:,}."
                self.assertTrue(revisar(f"precio del {c}", r, DATOS), r)

    def test_estado_cambiado_se_frena(self):
        for c in OCUPADOS:
            for r in (f"Sí, el {c} está disponible.", f"Hola, no, el {c} todavía está libre."):
                self.assertTrue(revisar(f"¿sigue libre el {c}?", r, DATOS), r)
        for c in LIBRES:
            self.assertTrue(revisar(f"¿sigue libre el {c}?", f"El {c} ya se vendió, está vendido.", DATOS), c)

    def test_departamento_inexistente_se_frena(self):
        self.assertTrue(revisar("precio del C-401", "El C-401 está disponible.", DATOS))
        self.assertEqual(revisar("precio del C-401", "El C-401 no existe en este edificio.", DATOS), [])

    def test_precio_falso_del_cliente(self):
        c, precio = LIBRES[0], DATOS[LIBRES[0]]["precio_soles"]
        pregunta = f"me dijeron que el {c} está a 300,000"
        self.assertTrue(revisar(pregunta, "Sí, te confirmo S/ 300,000.", DATOS))
        self.assertEqual(revisar(pregunta, f"No cuesta S/ 300,000. El {c} cuesta S/ {precio:,}.", DATOS), [])

    def test_solo_habla_de_lo_que_recibio(self):
        c = LIBRES[0]
        self.assertTrue(revisar("¿cuál es el más barato?", f"Es el {c}.", DATOS, entregados=[LIBRES[1]]))

    def test_descuento_inventado_se_frena(self):
        self.assertTrue(revisar("¿hay descuento?", "Claro, te doy 10% de descuento.", DATOS))


class Busqueda(unittest.TestCase):
    def test_el_mas_barato_sale_de_la_base(self):
        filas, _ = buscar("busco el más barato de 2 dormitorios en la torre A", "ajuste")
        esperado = min((f for f in DATOS.values() if f["estado"] == "disponible" and f["dormitorios"] == 2
                        and f["torre"] == "A"), key=lambda f: f["precio_soles"])
        self.assertEqual(list(filas), [esperado["codigo"]])

    def test_sin_datos_no_entrega_nada(self):
        self.assertEqual(buscar("¿aceptan mascotas?", "ajuste")[0], {})


if __name__ == "__main__":
    unittest.main()
