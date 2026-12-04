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
        # Tiempos con 2 decimales (1234 = 12.34 s), gana el menor, penaliza +2.00
        self.cubo = Disciplina.objects.create(
            nombre="Cubo 3x3",
            tipo_competencia=Disciplina.TipoCompetencia.MARCA,
            gana_menor=True,
            unidad="s",
            decimales=2,
            penalizacion=200,
        )
        self.mesa1 = self.crear_espacio("Mesa 1")
        self.mesa2 = self.crear_espacio("Mesa 2")
        self.contador = 0

    # --- Atajos -----------------------------------------------------------

    def crear_espacio(self, nombre):
        espacio = Espacio.objects.create(nombre=nombre, ubicacion="Hall", tipo="Mesa")
        espacio.disciplinas.add(self.ajedrez, self.cubo)
        return espacio

    def crear_participante(self, nombre, rol=Participante.Rol.JUGADOR):
        self.contador += 1
        cuerpo = str(20_000_000 + self.contador)
        return Participante.objects.create(
            nombre_completo=nombre,
            rut=f"{cuerpo}-{calcular_dv(cuerpo)}",
            correo=f"persona{self.contador}@test.cl",
            rol=rol,
        )

    def crear_torneo(self, nombre, formato=Torneo.Formato.ELIMINACION_DIRECTA,
                     disciplina=None, cupo=16, clasifican=None,
                     estado=Torneo.Estado.INSCRIPCIONES_ABIERTAS, ronda=0,
                     intentos=None, mejores=0, peores=0):
        disciplina = disciplina or self.ajedrez
        if disciplina.es_marca and intentos is None:
            intentos, mejores, peores = 5, 1, 1  # promedio de 5 sin el mejor y el peor
        return Torneo.objects.create(
            evento=self.evento,
            disciplina=disciplina,
            nombre=nombre,
            formato=formato,
            cupo_maximo=cupo,
            clasifican_por_ronda=clasifican,
            estado=estado,
            ronda_actual=ronda,
            intentos=intentos,
            descartar_mejores=mejores,
            descartar_peores=peores,
        )

    def inscribir(self, torneo, participante, estado=Inscripcion.Estado.CONFIRMADA):
        return Inscripcion.objects.create(torneo=torneo, participante=participante, estado=estado)

    def inscribir_nuevos(self, torneo, *nombres):
        return [self.inscribir(torneo, self.crear_participante(n)) for n in nombres]

    def poner_en_juego(self, partida, espacio):
        respuesta = self.client.patch(
            f"/api/partidas/{partida.pk}/",
            {"espacio": espacio.pk, "estado": "en_juego"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)

    def intento(self, inscripcion, numero, valor, partida=None, **extra):
        """Registra un intento por la API. valor None = intento nulo."""
        datos = {"inscripcion": inscripcion.pk, "numero": numero, "registrado_por": "Juez", **extra}
        if partida is not None:
            datos["partida"] = partida.pk
        if valor is None:
            datos["nulo"] = True
        else:
            datos["valor"] = valor
        return self.client.post("/api/intentos/", datos, format="json")

    def cargar(self, inscripcion, valores, partida=None):
        for numero, valor in enumerate(valores, start=1):
            respuesta = self.intento(inscripcion, numero, valor, partida)
            self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)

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
    def test_ronda_completa_con_descartes(self):
        torneo = self.crear_torneo(
            "Cubo 3x3", formato=Torneo.Formato.POR_MARCA, disciplina=self.cubo, clasifican=2
        )
        lento, rapido, con_dnf = self.inscribir_nuevos(torneo, "Lento", "Rápido", "Con DNF")

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)

        # Sin intentos no se puede avanzar
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        # 5 intentos, sin el mejor ni el peor
        self.cargar(lento, [1000, 1100, 1200, 1300, 1400])   # 12.00
        self.cargar(rapido, [900, None, 1000, 1100, 1200])   # 11.00 (el nulo es el peor)
        self.cargar(con_dnf, [None, None, 800, 800, 800])    # 2 nulos: marca nula

        # El torneo define 5 intentos: no hay un sexto
        respuesta = self.intento(rapido, 6, 999)
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("numero", respuesta.data)

        respuesta = self.client.get(f"/api/torneos/{torneo.pk}/tabla/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        filas = respuesta.data["filas"]
        self.assertEqual([f["inscripcion"] for f in filas], [rapido.pk, lento.pk, con_dnf.pk])
        self.assertEqual([f["resultado"] for f in filas], ["11.00", "12.00", "Nulo"])
        self.assertEqual(respuesta.data["marca"]["intentos"], 5)

        # Pasan los 2 mejores
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["ronda_actual"], 2)
        con_dnf.refresh_from_db()
        rapido.refresh_from_db()
        self.assertEqual(con_dnf.ronda_alcanzada, 1)
        self.assertEqual(rapido.ronda_alcanzada, 2)

        # El eliminado ya no puede cargar intentos en la ronda 2
        respuesta = self.intento(con_dnf, 1, 900)
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        # Ronda 2 = final (corren 2 y clasifican 2): al completarla, se cierra
        self.cargar(lento, [1000, 1000, 1000, 1000, 1000])   # 10.00
        self.cargar(rapido, [1100, 1100, 1100, 1100, 1100])  # 11.00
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


class ConfiguracionTest(BaseAPITest):
    """Nada viene fijo: cada disciplina y cada torneo definen sus marcas."""

    def test_disciplina_por_marcas_sin_listas_fijas(self):
        respuesta = self.client.post(
            "/api/disciplinas/",
            {"nombre": "Lanzamiento de dardos", "tipo_competencia": "marca",
             "gana_menor": False, "unidad": "pts"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        self.assertEqual(respuesta.data["decimales"], 0)
        self.assertEqual(respuesta.data["penalizacion"], 0)

    def test_disciplina_reglas_de_campos(self):
        respuesta = self.client.post(
            "/api/disciplinas/",
            {"nombre": "Natación", "tipo_competencia": "marca", "decimales": 4},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("decimales", respuesta.data)

        respuesta = self.client.post(
            "/api/disciplinas/",
            {"nombre": "Damas", "tipo_competencia": "enfrentamiento", "unidad": "s"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unidad", respuesta.data)

    def test_no_se_cambia_la_escala_con_torneos(self):
        self.crear_torneo("Cubo", disciplina=self.cubo)
        respuesta = self.client.patch(
            f"/api/disciplinas/{self.cubo.pk}/", {"decimales": 3}, format="json"
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("decimales", respuesta.data)

    def test_torneo_define_sus_intentos(self):
        base = {"evento": self.evento.pk, "disciplina": self.cubo.pk, "nombre": "Cubo",
                "formato": "eliminacion_directa", "cupo_maximo": 4}

        respuesta = self.client.post("/api/torneos/", base, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("intentos", respuesta.data)

        respuesta = self.client.post(
            "/api/torneos/", {**base, "intentos": 3, "descartar_mejores": 1, "descartar_peores": 2},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("descartar_peores", respuesta.data)

        # Duelos 1 vs 1 por marcas: eliminación con una disciplina por marcas
        respuesta = self.client.post("/api/torneos/", {**base, "intentos": 3}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        self.assertEqual(respuesta.data["marca"]["descripcion"], "Promedio de 3 intentos. Gana la marca menor.")

    def test_torneo_por_resultado_no_lleva_intentos(self):
        respuesta = self.client.post(
            "/api/torneos/",
            {"evento": self.evento.pk, "disciplina": self.ajedrez.pk, "nombre": "Ajedrez",
             "formato": "por_puntos", "cupo_maximo": 8, "intentos": 3},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("intentos", respuesta.data)

    def test_una_partida_por_ronda(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b, c = self.inscribir_nuevos(torneo, "A", "B", "C")
        Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b)
        respuesta = self.client.post(
            "/api/partidas/", {"torneo": torneo.pk, "jugador_a": c.pk, "jugador_b": a.pk},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("jugador_b", respuesta.data)


class DueloPorMarcasTest(BaseAPITest):
    """Eliminación con una disciplina por marcas: la partida la decide la API."""

    def preparar(self):
        torneo = self.crear_torneo("Duelos de cubo", disciplina=self.cubo, intentos=3)
        a, b = self.inscribir_nuevos(torneo, "Ana", "Beto")
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        (partida,) = torneo.partidas.all()
        return torneo, partida, a, b

    def test_la_marca_decide_el_duelo(self):
        torneo, partida, a, b = self.preparar()

        # Antes de ponerla en juego no se registran intentos
        respuesta = self.intento(a, 1, 1000, partida)
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("partida", respuesta.data)

        self.poner_en_juego(partida, self.mesa1)
        self.cargar(a, [1000, 1100, 1200], partida)          # 11.00
        self.cargar(b, [900, 1000], partida)

        # Falta un intento de Beto: sigue en juego y no se puede poner el resultado a mano
        partida.refresh_from_db()
        self.assertEqual(partida.estado, Partida.Estado.EN_JUEGO)
        respuesta = self.client.post(
            "/api/resultados/",
            {"partida": partida.pk, "ganador": a.pk, "registrado_por": "Juez"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

        # Con penalización (+2.00): 9.00, 10.00, 12.00 = 10.33 -> gana Beto
        respuesta = self.intento(b, 3, 1000, partida, penalizado=True)
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        self.assertEqual(respuesta.data["texto"], "12.00+")

        respuesta = self.client.get(f"/api/partidas/{partida.pk}/")
        self.assertEqual(respuesta.data["estado"], "finalizada")
        self.assertEqual(respuesta.data["ganador_nombre"], "Beto")
        self.assertEqual(respuesta.data["marcas"]["a"]["resultado"], "11.00")
        self.assertEqual(respuesta.data["marcas"]["b"]["resultado"], "10.33")

        # Se corrige un intento de Beto: queda nulo y su marca es nula -> gana Ana
        intento = partida.intentos.get(inscripcion=b, numero=1)
        respuesta = self.client.patch(f"/api/intentos/{intento.pk}/", {"nulo": True}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        partida.refresh_from_db()
        self.assertEqual(partida.resultado.ganador, a)

        # Se borra un intento: la partida vuelve a en juego y pierde su resultado
        respuesta = self.client.delete(f"/api/intentos/{intento.pk}/")
        self.assertEqual(respuesta.status_code, status.HTTP_204_NO_CONTENT)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, Partida.Estado.EN_JUEGO)
        self.assertFalse(ResultadoPartida.objects.filter(partida=partida).exists())

        # Se vuelve a cargar y el torneo cierra con la final
        self.cargar(b, [900], partida)
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["campeon"], "Beto")

    def test_empate_de_marcas_lo_decide_el_juez(self):
        torneo, partida, a, b = self.preparar()
        self.poner_en_juego(partida, self.mesa1)
        self.cargar(a, [1000, 1100, 1200], partida)
        self.cargar(b, [1200, 1100, 1000], partida)  # mismo promedio y mismo mejor intento

        partida.refresh_from_db()
        self.assertEqual(partida.estado, Partida.Estado.EN_JUEGO)

        datos = {"partida": partida.pk, "registrado_por": "Juez", "observaciones": "Desempate"}
        respuesta = self.client.post("/api/resultados/", datos, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ganador", respuesta.data)

        respuesta = self.client.post("/api/resultados/", {**datos, "ganador": a.pk}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, Partida.Estado.FINALIZADA)

    def test_gana_el_mayor_y_sin_penalizacion(self):
        dardos = Disciplina.objects.create(
            nombre="Dardos", tipo_competencia=Disciplina.TipoCompetencia.MARCA,
            gana_menor=False, unidad="pts",
        )
        self.mesa1.disciplinas.add(dardos)
        torneo = self.crear_torneo("Dardos", disciplina=dardos, intentos=3, peores=2)  # mejor de 3
        a, b = self.inscribir_nuevos(torneo, "Ana", "Beto")
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        (partida,) = torneo.partidas.all()
        self.poner_en_juego(partida, self.mesa1)

        respuesta = self.intento(a, 1, 40, partida, penalizado=True)
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("penalizado", respuesta.data)

        self.cargar(a, [40, 60, 20], partida)  # mejor: 60
        self.cargar(b, [55, 50, 58], partida)  # mejor: 58
        partida.refresh_from_db()
        self.assertEqual(partida.resultado.ganador, a)


class FinalizarPorPuntosTest(BaseAPITest):
    def test_finalizar_exige_ronda_terminada_y_da_campeon(self):
        torneo = self.crear_torneo("Ajedrez liga", formato=Torneo.Formato.POR_PUNTOS)
        a, b = self.inscribir_nuevos(torneo, "Ana", "Beto")
        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(len(respuesta.data["partidas_creadas"]), 1)

        # iniciar armó el pareo solo: ya no se puede crear otro para los mismos
        respuesta = self.client.post(
            "/api/partidas/", {"torneo": torneo.pk, "jugador_a": a.pk, "jugador_b": b.pk},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        (partida,) = torneo.partidas.all()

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

    def test_siguiente_ronda_por_puntos_arma_la_siguiente(self):
        torneo = self.crear_torneo("Ajedrez liga", formato=Torneo.Formato.POR_PUNTOS)
        a, b = self.inscribir_nuevos(torneo, "Ana", "Beto")
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        (partida,) = torneo.partidas.all()
        self.jugar(partida, self.mesa1, a)

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(respuesta.data["estado"], "en_curso")
        self.assertEqual(respuesta.data["ronda_actual"], 2)
        # Solo hay dos jugadores: se vuelven a enfrentar en la ronda 2
        self.assertEqual(torneo.partidas.filter(ronda=2).count(), 1)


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


class RolesEIngresoTest(BaseAPITest):
    """Roles de participante y control de ingreso del portero."""

    def ingreso(self, persona):
        return self.client.post(
            f"/api/eventos/{self.evento.pk}/registrar_ingreso/",
            {"participante": persona.pk},
            format="json",
        )

    def test_por_rut_trae_el_rol(self):
        juez = self.crear_participante("Jueza Rojas", rol=Participante.Rol.JUEZ)
        respuesta = self.client.get("/api/participantes/por_rut/", {"rut": juez.rut})
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["rol"], "juez")

    def test_filtro_por_rol(self):
        self.crear_participante("Jugador Uno")
        self.crear_participante("Portero Uno", rol=Participante.Rol.PORTERO)
        respuesta = self.client.get("/api/participantes/", {"rol": "portero"})
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual([p["nombre_completo"] for p in respuesta.data], ["Portero Uno"])

    def test_inscribir_a_un_juez_responde_400(self):
        torneo = self.crear_torneo("Ajedrez rápido")
        juez = self.crear_participante("Jueza Rojas", rol=Participante.Rol.JUEZ)
        respuesta = self.client.post(
            "/api/inscripciones/", {"torneo": torneo.pk, "participante": juez.pk}, format="json"
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("participante", respuesta.data)

    def test_jugador_inscrito_no_cambia_de_rol(self):
        torneo = self.crear_torneo("Ajedrez rápido")
        persona = self.crear_participante("Ana Pérez")
        self.inscribir(torneo, persona)
        respuesta = self.client.patch(
            f"/api/participantes/{persona.pk}/", {"rol": "juez"}, format="json"
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("rol", respuesta.data)

    def test_asistencia_lista_solo_jugadores_del_evento(self):
        torneo = self.crear_torneo("Ajedrez rápido")
        ana = self.crear_participante("Ana Pérez")
        beto = self.crear_participante("Beto Díaz")
        self.inscribir(torneo, ana, estado=Inscripcion.Estado.PENDIENTE)
        self.inscribir(torneo, beto, estado=Inscripcion.Estado.CANCELADA)
        self.crear_participante("Jueza Rojas", rol=Participante.Rol.JUEZ)

        respuesta = self.client.get(f"/api/eventos/{self.evento.pk}/asistencia/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual([f["nombre_completo"] for f in respuesta.data], ["Ana Pérez"])
        self.assertFalse(respuesta.data[0]["ingresado"])
        self.assertEqual(len(respuesta.data[0]["torneos"]), 1)

    def test_registrar_ingreso_confirma_todos_sus_torneos(self):
        ajedrez = self.crear_torneo("Ajedrez rápido")
        cubo = self.crear_torneo("Cubo", formato=Torneo.Formato.POR_MARCA,
                                 disciplina=self.cubo, clasifican=4)
        ana = self.crear_participante("Ana Pérez")
        uno = self.inscribir(ajedrez, ana, estado=Inscripcion.Estado.PENDIENTE)
        dos = self.inscribir(cubo, ana, estado=Inscripcion.Estado.PENDIENTE)

        respuesta = self.ingreso(ana)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertTrue(all(fila["ok"] for fila in respuesta.data["torneos"]))
        for inscripcion in (uno, dos):
            inscripcion.refresh_from_db()
            self.assertTrue(inscripcion.check_in)
            self.assertEqual(inscripcion.estado, Inscripcion.Estado.CONFIRMADA)

        # Un segundo ingreso de la misma persona se rechaza
        respuesta = self.ingreso(ana)
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", respuesta.data)

    def test_registrar_ingreso_respeta_el_cupo(self):
        lleno = self.crear_torneo("Ajedrez con cupo 2", cupo=2)
        libre = self.crear_torneo("Ajedrez libre")
        self.inscribir_nuevos(lleno, "Uno", "Dos")
        ana = self.crear_participante("Ana Pérez")
        sin_cupo = self.inscribir(lleno, ana, estado=Inscripcion.Estado.PENDIENTE)
        con_cupo = self.inscribir(libre, ana, estado=Inscripcion.Estado.PENDIENTE)

        respuesta = self.ingreso(ana)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        por_torneo = {fila["torneo"]: fila["ok"] for fila in respuesta.data["torneos"]}
        self.assertEqual(por_torneo, {lleno.pk: False, libre.pk: True})
        sin_cupo.refresh_from_db()
        con_cupo.refresh_from_db()
        self.assertFalse(sin_cupo.check_in)
        self.assertTrue(con_cupo.check_in)

    def test_registrar_ingreso_sin_torneos_posibles_responde_400(self):
        lleno = self.crear_torneo("Ajedrez con cupo 2", cupo=2)
        self.inscribir_nuevos(lleno, "Uno", "Dos")
        ana = self.crear_participante("Ana Pérez")
        self.inscribir(lleno, ana, estado=Inscripcion.Estado.PENDIENTE)
        self.assertEqual(self.ingreso(ana).status_code, status.HTTP_400_BAD_REQUEST)

    def test_registrar_ingreso_de_un_portero_responde_400(self):
        portero = self.crear_participante("Portero Uno", rol=Participante.Rol.PORTERO)
        self.assertEqual(self.ingreso(portero).status_code, status.HTTP_400_BAD_REQUEST)
