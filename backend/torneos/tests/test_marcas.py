"""Pruebas del cálculo de marcas (torneos/marcas.py). No usan la base de datos."""
from django.test import SimpleTestCase

from torneos.marcas import (
    Regla,
    calcular_resultado,
    comparar,
    describir,
    formatear,
    ordenar_ranking,
    resumen_competidor,
    texto_intento,
    valor_efectivo,
)

# Reglas de ejemplo (el sistema no tiene ninguna fija: las define cada torneo)
PROMEDIO_5 = Regla(intentos=5, descartar_mejores=1, descartar_peores=1, penalizacion=200, decimales=2)
MEDIA_3 = Regla(intentos=3, penalizacion=200, decimales=2)
MEJOR_DE_3_MAYOR = Regla(intentos=3, descartar_peores=2, gana_menor=False, decimales=0)


def intentos(*datos):
    """intentos((1000, False, False), ...) -> lista de dicts numerados (valor, penalizado, nulo)."""
    return [
        {"numero": numero, "valor": valor, "penalizado": penalizado, "nulo": nulo}
        for numero, (valor, penalizado, nulo) in enumerate(datos, start=1)
    ]


def normales(*valores):
    return intentos(*[(v, False, False) for v in valores])


class PromedioConDescartesTest(SimpleTestCase):
    """5 intentos, se descartan el mejor y el peor (lo que en cubo se llama Ao5)."""

    def test_descarta_mejor_y_peor(self):
        self.assertEqual(calcular_resultado([1000, 1100, 1200, 1300, 1400], PROMEDIO_5), 1200)

    def test_un_nulo_cuenta_como_el_peor(self):
        self.assertEqual(calcular_resultado([1000, None, 1200, 1300, 1400], PROMEDIO_5), 1300)

    def test_mas_nulos_que_peores_descartados_da_nulo(self):
        self.assertIsNone(calcular_resultado([None, None, 1200, 1300, 1400], PROMEDIO_5))

    def test_redondea_a_la_unidad(self):
        # (1000 + 1001 + 1003) / 3 = 1001,33 -> 1001
        self.assertEqual(calcular_resultado([900, 1000, 1001, 1003, 2000], PROMEDIO_5), 1001)

    def test_penalizacion_configurable(self):
        self.assertEqual(valor_efectivo(1000, True, False, PROMEDIO_5), 1200)
        self.assertIsNone(valor_efectivo(1000, False, True, PROMEDIO_5))
        resumen = resumen_competidor(
            intentos(
                (1000, False, False),
                (1100, True, False),  # cuenta como 13.00
                (900, False, True),  # nulo
                (1200, False, False),
                (1250, False, False),
            ),
            PROMEDIO_5,
        )
        # Ordenados: 10.00 12.00 12.50 13.00 Nulo -> (12.00 + 12.50 + 13.00) / 3 = 12.50
        self.assertEqual(resumen["resultado"], "12.50")
        self.assertEqual(resumen["mejor"], "10.00")
        self.assertEqual(resumen["intentos"][1]["texto"], "13.00+")
        self.assertEqual(resumen["intentos"][2]["texto"], "Nulo")

    def test_cantidad_incorrecta_de_intentos(self):
        with self.assertRaises(ValueError):
            calcular_resultado([1000, 1100], PROMEDIO_5)


class MediaSinDescartesTest(SimpleTestCase):
    """3 intentos sin descartes (lo que en cubo se llama Mo3)."""

    def test_media_simple(self):
        self.assertEqual(calcular_resultado([1000, 1100, 1200], MEDIA_3), 1100)

    def test_cualquier_nulo_da_nulo(self):
        self.assertIsNone(calcular_resultado([1000, None, 1200], MEDIA_3))

    def test_con_penalizacion(self):
        valores = [valor_efectivo(1000, True, False, MEDIA_3), 1100, 1200]  # 12.00, 11.00, 12.00
        self.assertEqual(calcular_resultado(valores, MEDIA_3), 1167)


class GanaElMayorTest(SimpleTestCase):
    """Disciplinas donde gana la marca mayor (puntos, distancia)."""

    def test_mejor_de_3_se_queda_con_el_mayor(self):
        self.assertEqual(calcular_resultado([7, 12, 9], MEJOR_DE_3_MAYOR), 12)

    def test_ranking_de_mayor_a_menor(self):
        a = resumen_competidor(normales(7, 12, 9), MEJOR_DE_3_MAYOR)
        b = resumen_competidor(normales(15, 3, 4), MEJOR_DE_3_MAYOR)
        ranking = ordenar_ranking([a, b], MEJOR_DE_3_MAYOR)
        self.assertEqual([fila["resultado"] for fila in ranking], ["15", "12"])


class FormatoRankingYDueloTest(SimpleTestCase):
    def test_formato_de_texto(self):
        self.assertEqual(formatear(987, MEDIA_3), "9.87")
        self.assertEqual(formatear(6521, MEDIA_3), "65.21")
        self.assertEqual(formatear(None, MEDIA_3), "Nulo")
        self.assertEqual(formatear(7, MEJOR_DE_3_MAYOR), "7")
        self.assertEqual(texto_intento(1234, True, False, MEDIA_3), "14.34+")

    def test_ranking_marca_nulos_e_incompletos(self):
        rapido = resumen_competidor(normales(900, 900, 900, 900, 900), PROMEDIO_5)
        lento = resumen_competidor(normales(1500, 1500, 1500, 1500, 1500), PROMEDIO_5)
        con_nulos = resumen_competidor(
            intentos((None, False, True), (None, False, True), (700, False, False), (700, False, False), (700, False, False)),
            PROMEDIO_5,
        )
        incompleto = resumen_competidor(normales(500), PROMEDIO_5)

        ranking = ordenar_ranking([incompleto, con_nulos, lento, rapido], PROMEDIO_5)

        self.assertEqual([fila["resultado"] for fila in ranking], ["9.00", "15.00", "Nulo", ""])
        self.assertEqual([fila["posicion"] for fila in ranking], [1, 2, 3, 4])

    def test_desempate_por_mejor_intento(self):
        a = resumen_competidor(normales(1000, 1100, 1200), MEDIA_3)
        b = resumen_competidor(normales(900, 1200, 1200), MEDIA_3)
        # Los dos promedian 11.00; gana b porque su mejor intento (9.00) es menor
        self.assertEqual(ordenar_ranking([a, b], MEDIA_3)[0]["mejor"], "9.00")
        self.assertEqual(comparar(a, b, MEDIA_3), "b")

    def test_duelo_empate_total(self):
        a = resumen_competidor(normales(1000, 1100, 1200), MEDIA_3)
        b = resumen_competidor(normales(1200, 1100, 1000), MEDIA_3)
        self.assertIsNone(comparar(a, b, MEDIA_3))

    def test_duelo_exige_intentos_completos(self):
        a = resumen_competidor(normales(1000, 1100, 1200), MEDIA_3)
        b = resumen_competidor(normales(1000), MEDIA_3)
        with self.assertRaises(ValueError):
            comparar(a, b, MEDIA_3)


class DescripcionTest(SimpleTestCase):
    def test_textos(self):
        self.assertEqual(
            describir(PROMEDIO_5),
            "Promedio de 3 de 5 intentos (sin el mejor y el peor). Gana la marca menor.",
        )
        self.assertEqual(describir(MEDIA_3), "Promedio de 3 intentos. Gana la marca menor.")
        self.assertEqual(describir(MEJOR_DE_3_MAYOR), "Mejor de 3 intentos. Gana la marca mayor.")
        self.assertEqual(
            describir(Regla(intentos=6, descartar_peores=2)),
            "Promedio de 4 de 6 intentos (sin los 2 peores). Gana la marca menor.",
        )
