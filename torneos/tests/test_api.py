"""Pruebas de la API: reglas de negocio, acciones, roles e ingreso.

python manage.py test
(El usuario de MySQL necesita permiso para crear la base test_<DB_NAME>.)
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
    Pantalla,
    Participante,
    Partida,
    ResultadoPartida,
    Torneo,
)
from torneos.rut import calcular_dv


def rut_valido(numero):
    cuerpo = str(numero)
    return f"{cuerpo}-{calcular_dv(cuerpo)}"


class BaseTest(APITestCase):
    contador = 0  # para crear RUT y correos distintos en cada persona de prueba

    @classmethod
    def setUpTestData(cls):
        ahora = timezone.now()
        cls.evento = Evento.objects.create(
            nombre="Jornada de prueba", fecha_inicio=ahora, fecha_fin=ahora + timedelta(hours=8), estado="en_curso"
        )
        cls.otro_evento = Evento.objects.create(
            nombre="Otra jornada", fecha_inicio=ahora, fecha_fin=ahora + timedelta(hours=8)
        )
        cls.ajedrez = Disciplina.objects.create(nombre="Ajedrez", permite_empate=True)
        cls.tenis = Disciplina.objects.create(nombre="Tenis de mesa", permite_empate=False)
        cls.cubo = Disciplina.objects.create(
            nombre="Cubo 3x3", tipo_competencia="marca", unidad="s", decimales=2, penalizacion=200
        )
        cls.mesa1 = Espacio.objects.create(nombre="Mesa 1", ubicacion="Hall")
        cls.mesa1.disciplinas.set([cls.ajedrez, cls.tenis, cls.cubo])
        cls.mesa2 = Espacio.objects.create(nombre="Mesa 2", ubicacion="Hall")
        cls.mesa2.disciplinas.set([cls.ajedrez, cls.tenis, cls.cubo])

    def persona(self, rol="jugador", activo=True):
        BaseTest.contador += 1
        n = BaseTest.contador
        return Participante.objects.create(
            nombre_completo=f"Persona {n}", rut=rut_valido(20000000 + n), correo=f"persona{n}@demo.cl",
            rol=rol, activo=activo,
        )

    def torneo(self, **datos):
        valores = {
            "evento": self.evento, "disciplina": self.ajedrez, "nombre": "Torneo", "formato": "por_puntos",
            "cupo_maximo": 8, "estado": "inscripciones_abiertas",
        }
        valores.update(datos)
        return Torneo.objects.create(**valores)

    def inscribir(self, torneo, persona=None, estado="confirmada", semilla=None):
        return Inscripcion.objects.create(
            torneo=torneo, participante=persona or self.persona(), estado=estado, semilla=semilla
        )

    def intento(self, inscripcion, numero, valor, partida=None, ronda=1):
        datos = {"inscripcion": inscripcion.id, "ronda": ronda, "numero": numero, "valor": valor,
                 "registrado_por": "Juez"}
        if partida is not None:
            datos["partida"] = partida.id
        return self.client.post("/api/intentos/", datos, format="json")


class ValidacionesTest(BaseTest):
    def test_rut_valido_se_guarda_normalizado(self):
        rut = rut_valido(19876543)
        con_puntos = f"{rut[:2]}.{rut[2:5]}.{rut[5:]}"
        r = self.client.post("/api/participantes/", {
            "nombre_completo": "Ana Pérez", "rut": con_puntos, "correo": "ana@demo.cl"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED, r.data)
        self.assertEqual(r.data["rut"], rut)
        self.assertEqual(r.data["rol"], "jugador")

    def test_rut_invalido_400(self):
        r = self.client.post("/api/participantes/", {
            "nombre_completo": "Ana", "rut": "11.111.111-2", "correo": "a@demo.cl"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("rut", r.data)

    def test_patch_parcial_se_valida(self):
        r = self.client.patch(f"/api/eventos/{self.evento.id}/", {
            "fecha_fin": (self.evento.fecha_inicio - timedelta(hours=1)).isoformat()}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("fecha_fin", r.data)

    def test_borrado_protegido_409(self):
        self.torneo()
        r = self.client.delete(f"/api/disciplinas/{self.ajedrez.id}/")
        self.assertEqual(r.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("detail", r.data)

    def test_filtro_no_numerico_400(self):
        r = self.client.get("/api/torneos/?evento=abc")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inscripcion_repetida(self):
        torneo = self.torneo()
        persona = self.persona()
        datos = {"torneo": torneo.id, "participante": persona.id}
        self.assertEqual(self.client.post("/api/inscripciones/", datos, format="json").status_code, 201)
        r = self.client.post("/api/inscripciones/", datos, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", r.data)

    def test_cupo_lleno(self):
        torneo = self.torneo(cupo_maximo=2)
        self.inscribir(torneo)
        self.inscribir(torneo)
        r = self.client.post("/api/inscripciones/", {
            "torneo": torneo.id, "participante": self.persona().id, "estado": "confirmada"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("estado", r.data)

    def test_disciplina_con_torneos_no_cambia_decimales(self):
        self.torneo(disciplina=self.cubo, formato="por_marca", intentos=5, clasifican_por_ronda=2)
        r = self.client.patch(f"/api/disciplinas/{self.cubo.id}/", {"decimales": 3}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("decimales", r.data)

    def test_configuracion_de_torneo(self):
        base = {"evento": self.evento.id, "nombre": "X", "cupo_maximo": 8, "estado": "borrador"}
        r = self.client.post("/api/torneos/", {**base, "disciplina": self.ajedrez.id, "formato": "por_marca",
                                               "clasifican_por_ronda": 2}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("formato", r.data)
        r = self.client.post("/api/torneos/", {**base, "disciplina": self.cubo.id, "formato": "por_marca",
                                               "clasifican_por_ronda": 2, "intentos": 3,
                                               "descartar_mejores": 1, "descartar_peores": 2}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("descartar_peores", r.data)
        r = self.client.post("/api/torneos/", {**base, "disciplina": self.cubo.id, "formato": "eliminacion_directa",
                                               "intentos": 3}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.patch(f"/api/torneos/{r.data['id']}/", {"estado": "en_curso"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_misma_persona_no_juega_dos_partidas_a_la_vez(self):
        persona = self.persona()
        t1 = self.torneo(estado="en_curso", ronda_actual=1)
        t2 = self.torneo(disciplina=self.tenis, estado="en_curso", ronda_actual=1, formato="eliminacion_directa")
        p1 = Partida.objects.create(torneo=t1, ronda=1, jugador_a=self.inscribir(t1, persona),
                                    jugador_b=self.inscribir(t1), espacio=self.mesa1, estado="en_juego")
        p2 = Partida.objects.create(torneo=t2, ronda=1, jugador_a=self.inscribir(t2, persona),
                                    jugador_b=self.inscribir(t2))
        r = self.client.patch(f"/api/partidas/{p2.id}/", {"estado": "llamada", "espacio": self.mesa2.id}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("estado", r.data)
        # Y la mesa de la partida en juego tampoco se puede usar para llamar a otra.
        p3 = Partida.objects.create(torneo=t1, ronda=1, jugador_a=self.inscribir(t1), jugador_b=self.inscribir(t1))
        r = self.client.patch(f"/api/partidas/{p3.id}/", {"estado": "llamada", "espacio": p1.espacio_id}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("espacio", r.data)

    def test_mismo_jugador_en_a_y_b(self):
        torneo = self.torneo(estado="en_curso", ronda_actual=1)
        insc = self.inscribir(torneo)
        r = self.client.post("/api/partidas/", {"torneo": torneo.id, "ronda": 1, "jugador_a": insc.id,
                                                "jugador_b": insc.id}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("jugador_b", r.data)

    def test_ganador_ajeno_a_la_partida(self):
        torneo = self.torneo(estado="en_curso", ronda_actual=1)
        a, b, ajeno = self.inscribir(torneo), self.inscribir(torneo), self.inscribir(torneo)
        partida = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b,
                                         espacio=self.mesa1, estado="en_juego")
        r = self.client.post("/api/resultados/", {"partida": partida.id, "ganador": ajeno.id,
                                                  "registrado_por": "Juez"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("ganador", r.data)
        r = self.client.post("/api/resultados/", {"partida": partida.id, "ganador": None,
                                                  "registrado_por": "Juez"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)  # ajedrez por puntos admite empate
        partida.refresh_from_db()
        self.assertEqual(partida.estado, "finalizada")
        tabla = self.client.get(f"/api/torneos/{torneo.id}/tabla/").data
        self.assertEqual(tabla["filas"][0]["pts"], 0.5)


class FlujosTest(BaseTest):
    def jugar(self, partida, ganador):
        Partida.objects.filter(pk=partida.id).update(estado="en_juego")
        r = self.client.post("/api/resultados/", {"partida": partida.id, "ganador": ganador.id,
                                                  "registrado_por": "Juez"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)

    def test_eliminacion_completa_con_bye_para_la_semilla_1(self):
        torneo = self.torneo(disciplina=self.tenis, formato="eliminacion_directa")
        jugadores = [self.inscribir(torneo, semilla=s) for s in range(1, 6)]
        r = self.client.post(f"/api/torneos/{torneo.id}/iniciar/")
        self.assertEqual(r.status_code, 200, r.data)
        ronda1 = list(torneo.partidas.filter(ronda=1).order_by("id"))
        self.assertEqual(len(ronda1), 3)
        self.assertIsNone(ronda1[0].jugador_b)
        self.assertEqual(ronda1[0].jugador_a, jugadores[0])  # bye a la semilla 1
        self.assertEqual((ronda1[1].jugador_a, ronda1[1].jugador_b), (jugadores[1], jugadores[4]))
        self.assertEqual((ronda1[2].jugador_a, ronda1[2].jugador_b), (jugadores[2], jugadores[3]))
        # Sin terminar la ronda no avanza.
        self.assertEqual(self.client.post(f"/api/torneos/{torneo.id}/siguiente_ronda/").status_code, 400)
        self.jugar(ronda1[1], jugadores[1])
        self.jugar(ronda1[2], jugadores[3])
        self.assertEqual(self.client.post(f"/api/torneos/{torneo.id}/siguiente_ronda/").status_code, 200)
        ronda2 = list(torneo.partidas.filter(ronda=2).order_by("id"))
        self.assertEqual(len(ronda2), 2)  # 3 ganadores: bye para el mejor y una partida
        self.jugar(ronda2[1], ronda2[1].jugador_a)
        self.client.post(f"/api/torneos/{torneo.id}/siguiente_ronda/")
        final = torneo.partidas.get(ronda=3)
        self.jugar(final, final.jugador_b)
        r = self.client.post(f"/api/torneos/{torneo.id}/siguiente_ronda/")
        self.assertEqual(r.data["estado"], "finalizado")
        tabla = self.client.get(f"/api/torneos/{torneo.id}/tabla/").data
        self.assertEqual(tabla["campeon"]["inscripcion"], final.jugador_b_id)
        self.assertEqual(self.client.post(f"/api/torneos/{torneo.id}/finalizar/").status_code, 400)

    def test_ronda_por_marca_y_final(self):
        torneo = self.torneo(disciplina=self.cubo, formato="por_marca", intentos=3, clasifican_por_ronda=2)
        jugadores = [self.inscribir(torneo) for _ in range(3)]
        self.assertEqual(self.client.post(f"/api/torneos/{torneo.id}/iniciar/").status_code, 200)
        tiempos = {0: [1500, 1500, 1500], 1: [1200, 1300, 1400], 2: [1800, 1900, 2000]}
        for indice, valores in tiempos.items():
            for numero, valor in enumerate(valores, start=1):
                r = self.intento(jugadores[indice], numero, valor)
                self.assertEqual(r.status_code, 201, r.data)
        tabla = self.client.get(f"/api/torneos/{torneo.id}/tabla/").data
        self.assertEqual(tabla["filas"][0]["inscripcion"], jugadores[1].id)
        self.assertEqual(tabla["filas"][0]["resultado"], "13.00")
        self.assertIsNotNone(tabla["marca"])
        r = self.client.post(f"/api/torneos/{torneo.id}/siguiente_ronda/")
        self.assertEqual(r.data["ronda_actual"], 2)
        # En la ronda 2 corren solo los 2 clasificados: es la final.
        for indice in (0, 1):
            for numero in (1, 2, 3):
                self.assertEqual(self.intento(jugadores[indice], numero, 1000 + indice, ronda=2).status_code, 201)
        self.assertEqual(self.intento(jugadores[2], 1, 900, ronda=2).status_code, 400)  # quedó fuera
        r = self.client.post(f"/api/torneos/{torneo.id}/siguiente_ronda/")
        self.assertEqual(r.data["estado"], "finalizado")
        campeon = self.client.get(f"/api/torneos/{torneo.id}/tabla/").data["campeon"]
        self.assertEqual(campeon["inscripcion"], jugadores[0].id)

    def test_duelo_decidido_por_marcas(self):
        torneo = self.torneo(disciplina=self.cubo, formato="eliminacion_directa", intentos=3)
        a, b = self.inscribir(torneo, semilla=1), self.inscribir(torneo, semilla=2)
        self.client.post(f"/api/torneos/{torneo.id}/iniciar/")
        partida = torneo.partidas.get()
        r = self.client.patch(f"/api/partidas/{partida.id}/", {"estado": "en_juego", "espacio": self.mesa1.id},
                              format="json")
        self.assertEqual(r.status_code, 200, r.data)
        for numero in (1, 2, 3):
            self.assertEqual(self.intento(a, numero, 1500, partida).status_code, 201)
            self.assertEqual(self.intento(b, numero, 1500, partida).status_code, 201)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, "en_juego")  # empate total: decide el juez
        r = self.client.post("/api/resultados/", {"partida": partida.id, "ganador": b.id,
                                                  "registrado_por": "Juez", "observaciones": "Desempate"},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        # Corregir un intento de A lo vuelve a decidir la API.
        intento_a = a.intentos.get(numero=1)
        r = self.client.patch(f"/api/intentos/{intento_a.id}/", {"valor": 1000}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        resultado = ResultadoPartida.objects.get(partida=partida)
        self.assertEqual(resultado.ganador, a)
        # Borrar un intento deja el duelo incompleto: vuelve a jugarse.
        self.assertEqual(self.client.delete(f"/api/intentos/{intento_a.id}/").status_code, 204)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, "en_juego")
        self.assertFalse(ResultadoPartida.objects.filter(partida=partida).exists())

    def test_puntos_finalizar(self):
        torneo = self.torneo()
        a, b = self.inscribir(torneo), self.inscribir(torneo)
        self.client.post(f"/api/torneos/{torneo.id}/iniciar/")
        r = self.client.post("/api/partidas/", {"torneo": torneo.id, "ronda": 1, "jugador_a": a.id,
                                                "jugador_b": b.id}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.client.post(f"/api/torneos/{torneo.id}/finalizar/").status_code, 400)
        self.jugar(Partida.objects.get(pk=r.data["id"]), a)
        r = self.client.post(f"/api/torneos/{torneo.id}/finalizar/")
        self.assertEqual(r.status_code, 200)
        campeon = self.client.get(f"/api/torneos/{torneo.id}/tabla/").data["campeon"]
        self.assertEqual(campeon["inscripcion"], a.id)


class RolesEIngresoTest(BaseTest):
    def test_por_rut_trae_el_rol(self):
        juez = self.persona(rol="juez")
        r = self.client.get("/api/participantes/por_rut/", {"rut": juez.rut.replace("-", "")})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["rol"], "juez")
        self.assertEqual(self.client.get("/api/participantes/por_rut/", {"rut": rut_valido(30000001)}).status_code, 404)

    def test_filtro_por_rol(self):
        self.persona(rol="portero")
        self.persona()
        r = self.client.get("/api/participantes/?rol=portero")
        self.assertTrue(r.data)
        self.assertTrue(all(p["rol"] == "portero" for p in r.data))

    def test_inscribir_a_un_juez_400(self):
        r = self.client.post("/api/inscripciones/", {"torneo": self.torneo().id,
                                                     "participante": self.persona(rol="juez").id}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("participante", r.data)

    def test_jugador_inscrito_no_cambia_de_rol(self):
        persona = self.persona()
        self.inscribir(self.torneo(), persona, estado="pendiente")
        r = self.client.patch(f"/api/participantes/{persona.id}/", {"rol": "juez"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("rol", r.data)

    def test_lista_del_portero_solo_jugadores_del_evento(self):
        torneo = self.torneo()
        dentro = self.persona()
        self.inscribir(torneo, dentro, estado="pendiente")
        self.inscribir(self.torneo(evento=self.otro_evento), self.persona(), estado="pendiente")
        r = self.client.get(f"/api/eventos/{self.evento.id}/asistencia/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p["id"] for p in r.data], [dentro.id])
        self.assertFalse(r.data[0]["ingresado"])

    def test_registrar_ingreso_confirma_todo_y_respeta_el_cupo(self):
        persona = self.persona()
        abierto = self.torneo(nombre="Abierto")
        lleno = self.torneo(nombre="Lleno", cupo_maximo=2)
        self.inscribir(lleno)
        self.inscribir(lleno)
        i1 = self.inscribir(abierto, persona, estado="pendiente")
        i2 = self.inscribir(lleno, persona, estado="pendiente")
        r = self.client.post(f"/api/eventos/{self.evento.id}/registrar_ingreso/", {"participante": persona.id},
                             format="json")
        self.assertEqual(r.status_code, 200, r.data)
        por_inscripcion = {t["inscripcion_id"]: t for t in r.data["torneos"]}
        self.assertTrue(por_inscripcion[i1.id]["ok"])
        self.assertFalse(por_inscripcion[i2.id]["ok"])
        i1.refresh_from_db()
        self.assertEqual((i1.estado, i1.check_in), ("confirmada", True))
        # Un segundo ingreso responde 400.
        r = self.client.post(f"/api/eventos/{self.evento.id}/registrar_ingreso/", {"participante": persona.id},
                             format="json")
        self.assertEqual(r.status_code, 400)

    def test_ingreso_sin_torneos_400(self):
        r = self.client.post(f"/api/eventos/{self.evento.id}/registrar_ingreso/",
                             {"participante": self.persona().id}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_ingreso_de_un_portero_400(self):
        r = self.client.post(f"/api/eventos/{self.evento.id}/registrar_ingreso/",
                             {"participante": self.persona(rol="portero").id}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_tablero(self):
        r = self.client.get(f"/api/tablero/?evento={self.evento.id}")
        self.assertEqual(r.status_code, 200)
        for clave in ("en_juego", "llamados", "ultimos_resultados", "rankings"):
            self.assertIn(clave, r.data)
        self.assertEqual(self.client.get("/api/tablero/").status_code, 400)


class PantallasTest(BaseTest):
    def test_la_tv_se_registra_y_se_reconecta(self):
        r = self.client.post("/api/pantallas/registrar/", {"nombre": "Pantalla 01"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["tipo"], "sin_asignar")
        r2 = self.client.post("/api/pantallas/registrar/", {"nombre": "pantalla 01"}, format="json")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.data["id"], r.data["id"])
        self.assertEqual(self.client.post("/api/pantallas/registrar/", {"nombre": " "}, format="json").status_code, 400)
        vista = self.client.get(f"/api/pantallas/{r.data['id']}/vista/")
        self.assertTrue(vista.data["sin_asignar"])
        self.assertTrue(vista.data["pantalla"]["en_linea"])

    def test_cada_tipo_exige_lo_suyo(self):
        for tipo, campo in (("mesa", "espacio"), ("juego", "torneo"), ("evento", "evento")):
            r = self.client.post("/api/pantallas/", {"nombre": f"TV {tipo}", "tipo": tipo}, format="json")
            self.assertEqual(r.status_code, 400)
            self.assertIn(campo, r.data)

    def test_cambiar_de_mesa_a_juego_limpia_la_mesa(self):
        r = self.client.post("/api/pantallas/", {"nombre": "TV 1", "tipo": "mesa", "espacio": self.mesa1.id},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["orden"], 1)
        torneo = self.torneo()
        r = self.client.patch(f"/api/pantallas/{r.data['id']}/", {"tipo": "juego", "torneo": torneo.id}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIsNone(r.data["espacio"])

    def test_vista_de_mesa_muestra_la_partida_en_juego(self):
        torneo = self.torneo(estado="en_curso", ronda_actual=1)
        partida = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=self.inscribir(torneo),
                                         jugador_b=self.inscribir(torneo), espacio=self.mesa1, estado="en_juego")
        pantalla = Pantalla.objects.create(nombre="TV Mesa 1", tipo="mesa", espacio=self.mesa1)
        r = self.client.get(f"/api/pantallas/{pantalla.id}/vista/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["actual"]["id"], partida.id)

    def test_vista_de_juego_trae_la_tabla(self):
        torneo = self.torneo(estado="en_curso", ronda_actual=1)
        self.inscribir(torneo)
        pantalla = Pantalla.objects.create(nombre="TV Ajedrez", tipo="juego", torneo=torneo)
        r = self.client.get(f"/api/pantallas/{pantalla.id}/vista/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["tabla"]["formato"], "por_puntos")
        self.assertEqual(len(r.data["tabla"]["filas"]), 1)

    def test_vista_de_evento_trae_el_tablero(self):
        pantalla = Pantalla.objects.create(nombre="TV Entrada", tipo="evento", evento=self.evento)
        r = self.client.get(f"/api/pantallas/{pantalla.id}/vista/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["tablero"]["evento"]["id"], self.evento.id)

    def test_ordenar(self):
        a = Pantalla.objects.create(nombre="A", tipo="mesa", espacio=self.mesa1, orden=1)
        b = Pantalla.objects.create(nombre="B", tipo="mesa", espacio=self.mesa2, orden=2)
        r = self.client.post("/api/pantallas/ordenar/", {"orden": [b.id, a.id]}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p["id"] for p in r.data], [b.id, a.id])
        self.assertEqual(self.client.post("/api/pantallas/ordenar/", {"orden": [999]}, format="json").status_code, 400)
