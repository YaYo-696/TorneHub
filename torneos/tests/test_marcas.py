"""Pruebas del cálculo de marcas y del RUT (funciones puras, no usan la BD)."""

import unittest
from types import SimpleNamespace

from torneos import marcas
from torneos.rut import calcular_dv, normalizar_rut


def intento(valor, penalizado=False, nulo=False, numero=1):
    return SimpleNamespace(valor=None if nulo else valor, penalizado=penalizado, nulo=nulo, numero=numero)


def serie(*valores):
    """serie(1000, 1100, None) -> intentos; None = nulo."""
    return [intento(v, nulo=v is None, numero=i) for i, v in enumerate(valores, start=1)]


AO5 = marcas.Regla(intentos=5, descartar_mejores=1, descartar_peores=1, gana_menor=True, penalizacion=200, decimales=2)
MO3 = marcas.Regla(intentos=3, gana_menor=True, decimales=2)
SALTO = marcas.Regla(intentos=3, gana_menor=False, decimales=2)


class CalculoDeMarcasTest(unittest.TestCase):
    def test_ao5_descarta_mejor_y_peor(self):
        # 10.00 11.00 12.00 13.00 20.00 -> promedio de 11, 12, 13 = 12.00
        self.assertEqual(marcas.calcular_marca(serie(1000, 1100, 1200, 1300, 2000), AO5), 1200)

    def test_mo3_sin_descartes_redondea(self):
        # (1000 + 1001 + 1001) / 3 = 1000.67 -> 1001
        self.assertEqual(marcas.calcular_marca(serie(1000, 1001, 1001), MO3), 1001)

    def test_incompleto_no_tiene_marca(self):
        self.assertIsNone(marcas.calcular_marca(serie(1000, 1100), MO3))

    def test_un_nulo_se_descarta_como_peor(self):
        self.assertEqual(marcas.calcular_marca(serie(1000, 1100, 1200, 1300, None), AO5), 1200)

    def test_dos_nulos_en_ao5_dan_marca_nula(self):
        self.assertIsNone(marcas.calcular_marca(serie(1000, 1100, 1200, None, None), AO5))

    def test_nulo_en_mo3_da_marca_nula(self):
        self.assertIsNone(marcas.calcular_marca(serie(1000, 1100, None), MO3))

    def test_penalizacion_suma_al_valor(self):
        intentos = [intento(1000, penalizado=True), intento(1000), intento(1000)]
        regla = marcas.Regla(intentos=3, penalizacion=200, decimales=2)
        self.assertEqual(marcas.calcular_marca(intentos, regla), 1067)
        self.assertEqual(marcas.texto_intento(intentos[0], regla), "12.00+")

    def test_gana_el_mayor(self):
        self.assertEqual(marcas.mejor_intento(serie(500, 700, 600), SALTO), 700)
        self.assertEqual(marcas.decidir_duelo(serie(500, 700, 600), serie(500, 500, 500), SALTO), "a")

    def test_duelo_gana_menor_tiempo(self):
        self.assertEqual(marcas.decidir_duelo(serie(1500, 1500, 1500), serie(1400, 1400, 1400), MO3), "b")

    def test_duelo_empate_por_mejor_intento(self):
        # Misma marca (15.00), pero B tiene mejor intento: gana B.
        self.assertEqual(marcas.decidir_duelo(serie(1500, 1500, 1500), serie(1400, 1500, 1600), MO3), "b")

    def test_duelo_empate_total(self):
        self.assertEqual(marcas.decidir_duelo(serie(1500, 1500, 1500), serie(1500, 1500, 1500), MO3), "empate")

    def test_duelo_incompleto(self):
        self.assertIsNone(marcas.decidir_duelo(serie(1500, 1500), serie(1500, 1500, 1500), MO3))

    def test_ranking_nulos_e_incompletos_al_final(self):
        competidores = {
            "rapido": serie(900, 900, 900),
            "nulo": serie(800, None, 800),
            "incompleto": serie(700),
            "lento": serie(1200, 1200, 1200),
        }
        orden = sorted(competidores, key=lambda n: marcas.clave_ranking(marcas.resumen(competidores[n], MO3), MO3))
        self.assertEqual(orden, ["rapido", "lento", "nulo", "incompleto"])

    def test_formato_de_texto(self):
        self.assertEqual(marcas.formatear(987, 2), "9.87")
        self.assertEqual(marcas.formatear(58, 0), "58")
        self.assertEqual(marcas.formatear(5, 3), "0.005")
        self.assertEqual(marcas.formatear(None, 2), "Nulo")

    def test_descripcion_en_palabras(self):
        self.assertIn("sin el mejor ni el peor", marcas.describir_regla(AO5))
        self.assertIn("sin descartes", marcas.describir_regla(MO3))


class RutTest(unittest.TestCase):
    def test_rut_valido_con_puntos_y_guion(self):
        self.assertEqual(normalizar_rut("11.111.111-1"), "11111111-1")

    def test_rut_con_k_minuscula(self):
        cuerpo = "10000013"
        self.assertEqual(calcular_dv(cuerpo), "K")
        self.assertEqual(normalizar_rut("10.000.013-k"), "10000013-K")

    def test_rut_invalido(self):
        with self.assertRaises(ValueError):
            normalizar_rut("11.111.111-2")
        with self.assertRaises(ValueError):
            normalizar_rut("abc")


if __name__ == "__main__":
    unittest.main()
