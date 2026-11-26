"""Pruebas del cálculo de marcas (torneos/marcas.py). No usan la base de datos."""
from django.test import SimpleTestCase

from torneos.marcas import (
    calcular_promedio,
    formatear_tiempo,
    ordenar_ranking,
    resumen_competidor,
    texto_intento,
    tiempo_efectivo,
)


def intentos(*datos):
    """intentos((1000, "ninguna"), (None, "dnf"), ...) -> lista de dicts numerados."""
    return [
        {"numero": numero, "tiempo_cs": tiempo, "penalizacion": penalizacion}
        for numero, (tiempo, penalizacion) in enumerate(datos, start=1)
    ]


class Ao5Test(SimpleTestCase):
    def test_promedio_normal_descarta_mejor_y_peor(self):
        # Quedan 11.00, 12.00 y 13.00 -> 12.00
        self.assertEqual(calcular_promedio([1000, 1100, 1200, 1300, 1400], "ao5"), 1200)

    def test_un_dnf_cuenta_como_el_peor(self):
        # Ordenados: 10.00 12.00 13.00 14.00 DNF -> se promedian 12, 13 y 14
        self.assertEqual(calcular_promedio([1000, None, 1200, 1300, 1400], "ao5"), 1300)

    def test_dos_dnf_dan_promedio_dnf(self):
        self.assertIsNone(calcular_promedio([None, None, 1200, 1300, 1400], "ao5"))

    def test_redondea_a_la_centesima(self):
        # (1000 + 1001 + 1003) / 3 = 1001,33 -> 1001
        self.assertEqual(calcular_promedio([900, 1000, 1001, 1003, 2000], "ao5"), 1001)

    def test_mas_dos_suma_dos_segundos(self):
        self.assertEqual(tiempo_efectivo(1000, "mas_dos"), 1200)
        self.assertIsNone(tiempo_efectivo(1000, "dnf"))
        resumen = resumen_competidor(
            intentos(
                (1000, "ninguna"),
                (1100, "mas_dos"),  # cuenta como 13.00
                (None, "dnf"),
                (1200, "ninguna"),
                (1250, "ninguna"),
            ),
            "ao5",
        )
        # Ordenados: 10.00 12.00 12.50 13.00 DNF -> (12.00 + 12.50 + 13.00) / 3 = 12.50
        self.assertEqual(resumen["promedio"], "12.50")
        self.assertEqual(resumen["mejor"], "10.00")
        self.assertEqual(resumen["intentos"][1]["texto"], "13.00+")

    def test_cantidad_incorrecta_de_tiempos(self):
        with self.assertRaises(ValueError):
            calcular_promedio([1000, 1100], "ao5")


class Mo3Test(SimpleTestCase):
    def test_media_simple(self):
        self.assertEqual(calcular_promedio([1000, 1100, 1200], "mo3"), 1100)

    def test_cualquier_dnf_da_dnf(self):
        self.assertIsNone(calcular_promedio([1000, None, 1200], "mo3"))

    def test_con_mas_dos(self):
        tiempos = [tiempo_efectivo(1000, "mas_dos"), 1100, 1200]  # 12.00, 11.00, 12.00
        self.assertEqual(calcular_promedio(tiempos, "mo3"), 1167)


class FormatoYRankingTest(SimpleTestCase):
    def test_formato_de_texto(self):
        self.assertEqual(formatear_tiempo(987), "9.87")
        self.assertEqual(formatear_tiempo(6521), "1:05.21")
        self.assertEqual(formatear_tiempo(None), "DNF")
        self.assertEqual(texto_intento(1234, "mas_dos"), "14.34+")

    def test_ranking_promedio_dnf_e_incompletos(self):
        rapido = resumen_competidor(intentos(*[(900, "ninguna")] * 5), "ao5")
        lento = resumen_competidor(intentos(*[(1500, "ninguna")] * 5), "ao5")
        con_dnf = resumen_competidor(
            intentos((None, "dnf"), (None, "dnf"), (700, "ninguna"), (700, "ninguna"), (700, "ninguna")),
            "ao5",
        )
        incompleto = resumen_competidor(intentos((500, "ninguna")), "ao5")

        ranking = ordenar_ranking([incompleto, con_dnf, lento, rapido])

        self.assertEqual([fila["promedio"] for fila in ranking], ["9.00", "15.00", "DNF", ""])
        self.assertEqual([fila["posicion"] for fila in ranking], [1, 2, 3, 4])

    def test_desempate_por_mejor_single(self):
        a = resumen_competidor(intentos((1000, "ninguna"), (1100, "ninguna"), (1200, "ninguna")), "mo3")
        b = resumen_competidor(intentos((900, "ninguna"), (1200, "ninguna"), (1200, "ninguna")), "mo3")
        # Los dos promedian 11.00; gana b porque su mejor single (9.00) es menor
        ranking = ordenar_ranking([a, b])
        self.assertEqual(ranking[0]["mejor"], "9.00")
