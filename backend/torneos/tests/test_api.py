"""
Pruebas de la API con APITestCase.

Django crea una base de pruebas aparte (test_<DB_NAME>) y la borra al final:
el usuario de MySQL necesita permiso sobre ella (ver README).
"""
from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from torneos.models import (
    Disciplina,
    Espacio,
    Evento,
    Inscripcion,
    Participante,
    Partida,
    ResultadoPartida,
    Torneo,
)
from torneos.serializers import calcular_dv


class BaseAPITest(APITestCase):
    """Datos mínimos y atajos que usan todas las pruebas."""

    def setUp(self):
        ahora = timezone.now()
        self.evento = Evento.objects.create(
            nombre="Jornada de prueba",
            fecha_inicio=ahora,
            fecha_fin=ahora + timedelta(hours=8),
            estado=Evento.Estado.EN_CURSO,
        )
        self.ajedrez = Disciplina.objects.create(
            nombre="Ajedrez",
            tipo_competencia=Disciplina.TipoCompetencia.ENFRENTAMIENTO,
            permite_empate=True,
        )
        self.cubo = Disciplina.objects.create(
            nombre="Cubo 3x3",
            tipo_competencia=Disciplina.TipoCompetencia.MARCA,
            formato_marca=Disciplina.FormatoMarca.AO5,
        )
        self.mesa1 = self.crear_espacio("Mesa 1")
        self.mesa2 = self.crear_espacio("Mesa 2")
        self.contador = 0

    # --- Atajos -----------------------------------------------------------

    def crear_espacio(self, nombre):
        espacio = Espacio.objects.create(nombre=nombre, ubicacion="Hall", tipo=Espacio.Tipo.MESA)
        espacio.disciplinas.add(self.ajedrez)
        return espacio

    def crear_participante(self, nombre):
        self.contador += 1
        cuerpo = str(20_000_000 + self.contador)
        return Participante.objects.create(
            nombre_completo=nombre,
            rut=f"{cuerpo}-{calcular_dv(cuerpo)}",
            correo=f"persona{self.contador}@test.cl",
        )

    def crear_torneo(self, nombre, formato=Torneo.Formato.ELIMINACION_DIRECTA,
                     disciplina=None, cupo=16, clasifican=None,
                     estado=Torneo.Estado.INSCRIPCIONES_ABIERTAS, ronda=0):
        return Torneo.objects.create(
            evento=self.evento,
            disciplina=disciplina or self.ajedrez,
            nombre=nombre,
            formato=formato,
            cupo_maximo=cupo,
            clasifican_por_ronda=clasifican,
            estado=estado,
            ronda_actual=ronda,
        )

    def inscribir(self, torneo, participante, estado=Inscripcion.Estado.CONFIRMADA):
        return Inscripcion.objects.create(torneo=torneo, participante=participante, estado=estado)

    def inscribir_nuevos(self, torneo, *nombres):
        return [self.inscribir(torneo, self.crear_participante(n)) for n in nombres]

    def jugar(self, partida, espacio, ganador):
        """La partida pasa a en_juego en un espacio y se registra su resultado (por la API)."""
        respuesta = self.client.patch(
            f"/api/partidas/{partida.pk}/",
            {"espacio": espacio.pk, "estado": "en_juego"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        respuesta = self.client.post(
            "/api/resultados/",
            {"partida": partida.pk, "ganador": ganador.pk, "registrado_por": "Juez de prueba"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)


class ParticipanteTest(BaseAPITest):
    def test_rut_valido_se_guarda_normalizado(self):
        respuesta = self.client.post(
            "/api/participantes/",
            {"nombre_completo": "Ana Pérez", "rut": "12.345.678-5", "correo": "ana@test.cl"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        self.assertEqual(respuesta.data["rut"], "12345678-5")

    def test_rut_invalido_responde_400(self):
        respuesta = self.client.post(
            "/api/participantes/",
            {"nombre_completo": "Ana Pérez", "rut": "12.345.678-K", "correo": "ana@test.cl"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("rut", respuesta.data)

    def test_por_rut_encuentra_o_responde_404(self):
        persona = self.crear_participante("Luis Soto")
        respuesta = self.client.get("/api/participantes/por_rut/", {"rut": persona.rut})
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["id"], persona.pk)

        respuesta = self.client.get("/api/participantes/por_rut/", {"rut": "12.345.678-5"})
        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)


class ValidacionesTest(BaseAPITest):
    def test_patch_parcial_se_valida_con_lo_guardado(self):
        # Solo se envía fecha_fin; fecha_inicio se toma de lo que ya estaba guardado
        antes = self.evento.fecha_inicio - timedelta(hours=1)
        respuesta = self.client.patch(
            f"/api/eventos/{self.evento.pk}/", {"fecha_fin": antes.isoformat()}, format="json"
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("fecha_fin", respuesta.data)

    def test_borrado_protegido_responde_409(self):
        self.crear_torneo("Ajedrez rápido")
        respuesta = self.client.delete(f"/api/disciplinas/{self.ajedrez.pk}/")
        self.assertEqual(respuesta.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("detail", respuesta.data)
        self.assertTrue(Disciplina.objects.filter(pk=self.ajedrez.pk).exists())

    def test_inscripcion_repetida_responde_400(self):
        torneo = self.crear_torneo("Ajedrez rápido")
        persona = self.crear_participante("Ana Pérez")
        datos = {"torneo": torneo.pk, "participante": persona.pk}
        self.assertEqual(
            self.client.post("/api/inscripciones/", datos, format="json").status_code,
            status.HTTP_201_CREATED,
        )
        respuesta = self.client.post("/api/inscripciones/", datos, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", respuesta.data)

    def test_cupo_lleno(self):
        torneo = self.crear_torneo("Ajedrez con cupo 2", cupo=2)
        self.inscribir_nuevos(torneo, "Uno", "Dos")
        tercera = self.inscribir(
            torneo, self.crear_participante("Tres"), estado=Inscripcion.Estado.PENDIENTE
        )

        # Por la acción check_in
        respuesta = self.client.post(f"/api/inscripciones/{tercera.pk}/check_in/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", respuesta.data)

        # Y por PATCH
        respuesta = self.client.patch(
            f"/api/inscripciones/{tercera.pk}/", {"estado": "confirmada"}, format="json"
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("estado", respuesta.data)


class PartidaTest(BaseAPITest):
    def test_misma_persona_en_dos_partidas_a_la_vez(self):
        torneo1 = self.crear_torneo("Ajedrez A", formato=Torneo.Formato.POR_PUNTOS,
                                    estado=Torneo.Estado.EN_CURSO, ronda=1)
        torneo2 = self.crear_torneo("Ajedrez B", formato=Torneo.Formato.POR_PUNTOS,
                                    estado=Torneo.Estado.EN_CURSO, ronda=1)
        persona = self.crear_participante("Juega en los dos")
        rival1 = self.inscribir(torneo1, self.crear_participante("Rival 1"))
        rival2 = self.inscribir(torneo2, self.crear_participante("Rival 2"))

        Partida.objects.create(
            torneo=torneo1, ronda=1, espacio=self.mesa1, estado=Partida.Estado.LLAMADA,
            jugador_a=self.inscribir(torneo1, persona), jugador_b=rival1,
        )
        partida2 = Partida.objects.create(
            torneo=torneo2, ronda=1,
            jugador_a=self.inscribir(torneo2, persona), jugador_b=rival2,
        )

        respuesta = self.client.patch(
            f"/api/partidas/{partida2.pk}/",
            {"espacio": self.mesa2.pk, "estado": "llamada"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", respuesta.data)

    def test_mismo_jugador_en_a_y_b(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        (jugador,) = self.inscribir_nuevos(torneo, "Solo")
        respuesta = self.client.post(
            "/api/partidas/",
            {"torneo": torneo.pk, "jugador_a": jugador.pk, "jugador_b": jugador.pk},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("jugador_b", respuesta.data)

    def test_ganador_ajeno_a_la_partida(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b, ajeno = self.inscribir_nuevos(torneo, "A", "B", "Ajeno")
        partida = Partida.objects.create(
            torneo=torneo, ronda=1, espacio=self.mesa1, estado=Partida.Estado.EN_JUEGO,
            jugador_a=a, jugador_b=b,
        )
        respuesta = self.client.post(
            "/api/resultados/",
            {"partida": partida.pk, "ganador": ajeno.pk, "registrado_por": "Juez"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ganador", respuesta.data)

    def test_resultado_finaliza_y_al_borrarlo_vuelve_a_en_juego(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b = self.inscribir_nuevos(torneo, "A", "B")
        partida = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b)

        self.jugar(partida, self.mesa1, a)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, Partida.Estado.FINALIZADA)
        self.assertIsNotNone(partida.hora_fin)

        respuesta = self.client.delete(f"/api/resultados/{partida.resultado.pk}/")
        self.assertEqual(respuesta.status_code, status.HTTP_204_NO_CONTENT)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, Partida.Estado.EN_JUEGO)

    def test_borrar_inscripcion_que_ya_jugo_responde_409(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b = self.inscribir_nuevos(torneo, "A", "B")
        Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b)
        respuesta = self.client.delete(f"/api/inscripciones/{a.pk}/")
        self.assertEqual(respuesta.status_code, status.HTTP_409_CONFLICT)

        # Pero el torneo completo sí se puede borrar (RESTRICT, no PROTECT)
        respuesta = self.client.delete(f"/api/torneos/{torneo.pk}/")
        self.assertEqual(respuesta.status_code, status.HTTP_204_NO_CONTENT)


class FlujoEliminacionTest(BaseAPITest):
    def test_torneo_completo_con_bye(self):
        torneo = self.crear_torneo("Tenis de mesa")
        uno, dos, tres = self.inscribir_nuevos(torneo, "Uno", "Dos", "Tres")

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["estado"], "en_curso")
        self.assertEqual(respuesta.data["ronda_actual"], 1)

        # Ronda 1: sin semillas se ordena por id. Uno (el mejor) recibe el bye
        # y se juega Dos vs Tres.
        bye, partida = list(torneo.partidas.filter(ronda=1).order_by("id"))
        self.assertIsNone(bye.jugador_b)
        self.assertEqual(bye.jugador_a, uno)
        self.assertEqual(bye.estado, Partida.Estado.FINALIZADA)
        self.assertEqual(ResultadoPartida.objects.get(partida=bye).ganador, uno)
        self.assertEqual((partida.jugador_a, partida.jugador_b), (dos, tres))

        # No se puede avanzar con partidas sin terminar
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        self.jugar(partida, self.mesa1, tres)
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["ronda_actual"], 2)
        self.assertIsNone(respuesta.data["campeon"])

        # Ronda 2 (final): Uno vs Tres
        (final,) = torneo.partidas.filter(ronda=2)
        self.assertEqual((final.jugador_a, final.jugador_b), (uno, tres))
        self.jugar(final, self.mesa1, tres)

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["estado"], "finalizado")
        self.assertEqual(respuesta.data["campeon"], "Tres")

        respuesta = self.client.get(f"/api/torneos/{torneo.pk}/tabla/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(len(respuesta.data["rondas"]), 2)
        self.assertEqual(respuesta.data["campeon"], "Tres")

    def test_pareo_semilla_1_contra_la_ultima(self):
        torneo = self.crear_torneo("Ajedrez sembrado")
        jugadores = self.inscribir_nuevos(torneo, "S4", "S2", "S1", "S3")
        # Semillas cruzadas a propósito respecto del orden de inscripción
        for inscripcion, semilla in zip(jugadores, [4, 2, 1, 3]):
            inscripcion.semilla = semilla
            inscripcion.save()
        s4, s2, s1, s3 = jugadores

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)

        pareos = [
            (p.jugador_a, p.jugador_b) for p in torneo.partidas.filter(ronda=1).order_by("id")
        ]
        self.assertEqual(pareos, [(s1, s4), (s2, s3)])

    def test_con_impares_el_bye_es_para_la_semilla_1(self):
        torneo = self.crear_torneo("Ajedrez impar")
        jugadores = self.inscribir_nuevos(torneo, "S3", "S1", "S5", "S2", "S4")
        for inscripcion, semilla in zip(jugadores, [3, 1, 5, 2, 4]):
            inscripcion.semilla = semilla
            inscripcion.save()
        s3, s1, s5, s2, s4 = jugadores

        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")

        bye, *resto = list(torneo.partidas.filter(ronda=1).order_by("id"))
        self.assertEqual((bye.jugador_a, bye.jugador_b), (s1, None))
        self.assertEqual([(p.jugador_a, p.jugador_b) for p in resto], [(s2, s5), (s3, s4)])

    def test_no_inicia_con_menos_de_dos(self):
        torneo = self.crear_torneo("Solitario")
        self.inscribir_nuevos(torneo, "Uno")
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", respuesta.data)


class FlujoMarcaTest(BaseAPITest):
    def cargar(self, inscripcion, tiempos):
        """tiempos: lista de 5 valores en centésimas; None = DNF."""
        for numero, tiempo in enumerate(tiempos, start=1):
            datos = {
                "inscripcion": inscripcion.pk,
                "numero": numero,
                "registrado_por": "Juez",
                "penalizacion": "dnf" if tiempo is None else "ninguna",
            }
            if tiempo is not None:
                datos["tiempo_cs"] = tiempo
            respuesta = self.client.post("/api/intentos/", datos, format="json")
            self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)

    def test_ronda_ao5_completa(self):
        torneo = self.crear_torneo(
            "Cubo 3x3", formato=Torneo.Formato.POR_MARCA, disciplina=self.cubo, clasifican=2
        )
        lento, rapido, con_dnf = self.inscribir_nuevos(torneo, "Lento", "Rápido", "Con DNF")

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)

        # Sin intentos no se puede avanzar
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        self.cargar(lento, [1000, 1100, 1200, 1300, 1400])   # Ao5 = 12.00
        self.cargar(rapido, [900, None, 1000, 1100, 1200])   # Ao5 = 11.00
        self.cargar(con_dnf, [None, None, 800, 800, 800])    # Ao5 = DNF

        # Un sexto intento no existe en Ao5
        respuesta = self.client.post(
            "/api/intentos/",
            {"inscripcion": rapido.pk, "numero": 6, "tiempo_cs": 999, "registrado_por": "Juez"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("numero", respuesta.data)

        respuesta = self.client.get(f"/api/torneos/{torneo.pk}/tabla/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        filas = respuesta.data["filas"]
        self.assertEqual([f["inscripcion"] for f in filas], [rapido.pk, lento.pk, con_dnf.pk])
        self.assertEqual([f["promedio"] for f in filas], ["11.00", "12.00", "DNF"])

        # Pasan los 2 mejores
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["ronda_actual"], 2)
        con_dnf.refresh_from_db()
        rapido.refresh_from_db()
        self.assertEqual(con_dnf.ronda_alcanzada, 1)
        self.assertEqual(rapido.ronda_alcanzada, 2)

        # El eliminado ya no puede cargar intentos en la ronda 2
        respuesta = self.client.post(
            "/api/intentos/",
            {"inscripcion": con_dnf.pk, "numero": 1, "tiempo_cs": 900, "registrado_por": "Juez"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        # Ronda 2 = final (corren 2 y clasifican 2): al completarla, se cierra
        self.cargar(lento, [1000, 1000, 1000, 1000, 1000])   # Ao5 = 10.00
        self.cargar(rapido, [1100, 1100, 1100, 1100, 1100])  # Ao5 = 11.00
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["estado"], "finalizado")
        self.assertEqual(respuesta.data["campeon"], "Lento")  # el primero de la final

    def test_menos_inscritos_que_clasificados_cierra_en_la_ronda_1(self):
        torneo = self.crear_torneo(
            "Cubo chico", formato=Torneo.Formato.POR_MARCA, disciplina=self.cubo, clasifican=8
        )
        uno, dos = self.inscribir_nuevos(torneo, "Uno", "Dos")
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")

        # Aunque sea la final, primero se exigen todos los intentos
        self.cargar(uno, [1200, 1200, 1200, 1200, 1200])
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        self.cargar(dos, [900, 900, 900, 900, 900])
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["estado"], "finalizado")
        self.assertEqual(respuesta.data["ronda_actual"], 1)
        self.assertEqual(respuesta.data["campeon"], "Dos")


class FinalizarPorPuntosTest(BaseAPITest):
    def test_finalizar_exige_ronda_terminada_y_da_campeon(self):
        torneo = self.crear_torneo("Ajedrez liga", formato=Torneo.Formato.POR_PUNTOS)
        a, b = self.inscribir_nuevos(torneo, "Ana", "Beto")
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")

        respuesta = self.client.post(
            "/api/partidas/", {"torneo": torneo.pk, "jugador_a": a.pk, "jugador_b": b.pk},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        partida = Partida.objects.get(pk=respuesta.data["id"])

        # Con una partida sin terminar no se puede cerrar
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/finalizar/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", respuesta.data)

        self.jugar(partida, self.mesa1, b)
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/finalizar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["estado"], "finalizado")
        self.assertEqual(respuesta.data["campeon"], "Beto")

        respuesta = self.client.get(f"/api/torneos/{torneo.pk}/tabla/")
        self.assertEqual(respuesta.data["filas"][0]["participante_nombre"], "Beto")
        self.assertEqual(respuesta.data["campeon"], "Beto")

    def test_finalizar_solo_para_por_puntos(self):
        torneo = self.crear_torneo("Tenis de mesa", estado=Torneo.Estado.EN_CURSO, ronda=1)
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/finalizar/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", respuesta.data)

    def test_siguiente_ronda_por_puntos_solo_avanza(self):
        torneo = self.crear_torneo("Ajedrez liga", formato=Torneo.Formato.POR_PUNTOS)
        a, b = self.inscribir_nuevos(torneo, "Ana", "Beto")
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        partida = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b)
        self.jugar(partida, self.mesa1, a)

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["estado"], "en_curso")
        self.assertEqual(respuesta.data["ronda_actual"], 2)


class TableroYAgendaTest(BaseAPITest):
    def test_tablero(self):
        respuesta = self.client.get("/api/tablero/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        respuesta = self.client.get("/api/tablero/", {"evento": self.evento.pk})
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        for clave in ("en_juego", "llamados", "ultimos_resultados", "rankings_marca"):
            self.assertIn(clave, respuesta.data)

    def test_agenda_muestra_el_llamado(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b = self.inscribir_nuevos(torneo, "A", "B")
        Partida.objects.create(
            torneo=torneo, ronda=1, espacio=self.mesa1, estado=Partida.Estado.LLAMADA,
            jugador_a=a, jugador_b=b,
        )
        respuesta = self.client.get(f"/api/participantes/{a.participante_id}/agenda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["llamado"]["espacio_nombre"], "Mesa 1")
        self.assertEqual(respuesta.data["llamado"]["rival_nombre"], "B")
