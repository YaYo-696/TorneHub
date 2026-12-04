"""
Pruebas del flujo rediseñado:
- los 4 errores encontrados en la revisión (ahora corregidos),
- entrada a la app con RUT + PIN y token,
- despacho automático de partidas a las mesas,
- pareos automáticos por puntos,
- panel del organizador, trabajo del juez, inscripción masiva y anular ingreso.
"""
from django.test import override_settings
from rest_framework import status

from torneos.models import Inscripcion, Participante, Partida, ResultadoPartida, Torneo

from .test_api import BaseAPITest

# Hash rápido solo para las pruebas (el real tarda a propósito)
PIN_RAPIDO = override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])


def llegar(*inscripciones):
    """Marca el ingreso (check_in) sin pasar por la API."""
    for inscripcion in inscripciones:
        inscripcion.check_in = True
        inscripcion.save(update_fields=["check_in"])


class ErroresCorregidosTest(BaseAPITest):
    def test_no_se_reabre_una_partida_si_la_mesa_ya_esta_ocupada(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b, c, d = self.inscribir_nuevos(torneo, "A", "B", "C", "D")
        primera = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b)
        self.jugar(primera, self.mesa1, a)
        # La mesa 1 quedó libre y otra partida empezó en ella
        segunda = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=c, jugador_b=d)
        self.poner_en_juego(segunda, self.mesa1)

        respuesta = self.client.delete(f"/api/resultados/{primera.resultado.pk}/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Mesa 1", respuesta.data["detail"])
        self.assertTrue(ResultadoPartida.objects.filter(partida=primera).exists())

    def test_no_se_reabre_si_un_jugador_esta_en_otra_partida(self):
        liga = self.crear_torneo("Liga", formato=Torneo.Formato.POR_PUNTOS,
                                 estado=Torneo.Estado.EN_CURSO, ronda=1)
        otro = self.crear_torneo("Otro", formato=Torneo.Formato.POR_PUNTOS,
                                 estado=Torneo.Estado.EN_CURSO, ronda=1)
        ana = self.crear_participante("Ana")
        a = self.inscribir(liga, ana)
        b = self.inscribir(liga, self.crear_participante("Beto"))
        primera = Partida.objects.create(torneo=liga, ronda=1, jugador_a=a, jugador_b=b)
        self.jugar(primera, self.mesa1, a)
        # Ana ya está jugando en el otro torneo
        segunda = Partida.objects.create(
            torneo=otro, ronda=1, jugador_a=self.inscribir(otro, ana),
            jugador_b=self.inscribir(otro, self.crear_participante("Carla")),
        )
        self.poner_en_juego(segunda, self.mesa2)

        respuesta = self.client.delete(f"/api/resultados/{primera.resultado.pk}/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Ana", respuesta.data["detail"])

    def test_no_se_convierte_una_partida_en_bye_a_mano(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b = self.inscribir_nuevos(torneo, "A", "B")
        partida = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b)
        respuesta = self.client.patch(f"/api/partidas/{partida.pk}/", {"jugador_b": None}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("jugador_b", respuesta.data)
        partida.refresh_from_db()
        self.assertEqual(partida.jugador_b, b)

    def test_registrar_ingreso_con_un_cuerpo_raro_responde_400(self):
        url = f"/api/eventos/{self.evento.pk}/registrar_ingreso/"
        for cuerpo in ([1], "texto", {"participante": "abc"}, {"participante": 999999}, {}):
            respuesta = self.client.post(url, cuerpo, format="json")
            self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST, cuerpo)

    def test_no_se_reactiva_la_inscripcion_de_alguien_que_ahora_es_juez(self):
        torneo = self.crear_torneo("Ajedrez")
        persona = self.crear_participante("Ana")
        inscripcion = self.inscribir(torneo, persona, estado=Inscripcion.Estado.CANCELADA)
        # Con la inscripción cancelada sí puede cambiar de rol
        persona.rol = Participante.Rol.JUEZ
        persona.save()

        for estado in ("pendiente", "confirmada"):
            respuesta = self.client.patch(
                f"/api/inscripciones/{inscripcion.pk}/", {"estado": estado}, format="json"
            )
            self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("participante", respuesta.data)

        # Y el check-in por torneo tampoco la reactiva
        inscripcion.estado = Inscripcion.Estado.PENDIENTE
        inscripcion.save()
        respuesta = self.client.post(f"/api/inscripciones/{inscripcion.pk}/check_in/")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)


@PIN_RAPIDO
class AccesoTest(BaseAPITest):
    def crear_juez(self, pin="1234"):
        respuesta = self.client.post(
            "/api/participantes/",
            {"nombre_completo": "Jueza Rojas", "rut": "12.345.678-5", "correo": "jueza@test.cl",
             "rol": "juez", "pin": pin},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        return Participante.objects.get(pk=respuesta.data["id"])

    def entrar(self, rut, pin=None):
        datos = {"rut": rut} if pin is None else {"rut": rut, "pin": pin}
        return self.client.post("/api/participantes/acceso/", datos, format="json")

    def test_el_staff_necesita_pin_y_no_se_devuelve(self):
        respuesta = self.client.post(
            "/api/participantes/",
            {"nombre_completo": "Portero", "rut": "11.111.111-1", "correo": "p@test.cl", "rol": "portero"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("pin", respuesta.data)

        juez = self.crear_juez()
        respuesta = self.client.get(f"/api/participantes/{juez.pk}/")
        self.assertTrue(respuesta.data["tiene_pin"])
        self.assertNotIn("pin", respuesta.data)
        self.assertNotEqual(juez.pin, "1234")  # se guarda con hash

        # Un PATCH sin PIN conserva el que tenía
        respuesta = self.client.patch(f"/api/participantes/{juez.pk}/", {"alias": "Profe"}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertTrue(respuesta.data["tiene_pin"])

    def test_entrada_de_jugador_y_de_juez(self):
        jugador = self.crear_participante("Ana")
        respuesta = self.entrar(jugador.rut)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["participante"]["rol"], "jugador")
        self.assertTrue(respuesta.data["token"])

        self.crear_juez()
        self.assertIn("pin", self.entrar("12.345.678-5").data)          # falta el PIN
        self.assertIn("pin", self.entrar("12.345.678-5", "9999").data)  # PIN incorrecto
        respuesta = self.entrar("12345678-5", "1234")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["participante"]["rol"], "juez")

        self.assertEqual(self.entrar("11.111.111-1").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.entrar("12.345.678-K").status_code, status.HTTP_400_BAD_REQUEST)

    def test_el_token_dice_quien_registra(self):
        torneo = self.crear_torneo("Ajedrez", formato=Torneo.Formato.POR_PUNTOS,
                                   estado=Torneo.Estado.EN_CURSO, ronda=1)
        a, b = self.inscribir_nuevos(torneo, "A", "B")
        partida = Partida.objects.create(torneo=torneo, ronda=1, jugador_a=a, jugador_b=b)
        self.poner_en_juego(partida, self.mesa1)

        # Con sesión de jugador no se registran resultados
        token_jugador = self.entrar(a.participante.rut).data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token_jugador}")
        respuesta = self.client.post("/api/resultados/", {"partida": partida.pk, "ganador": a.pk}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

        # Con sesión de juez, registrado_por es su nombre aunque se envíe otro
        self.crear_juez()
        self.client.credentials()
        token_juez = self.entrar("12.345.678-5", "1234").data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token_juez}")
        respuesta = self.client.post(
            "/api/resultados/",
            {"partida": partida.pk, "ganador": a.pk, "registrado_por": "Otro nombre"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED, respuesta.data)
        self.assertEqual(respuesta.data["registrado_por"], "Jueza Rojas")

        # Un token falso responde 401
        self.client.credentials(HTTP_AUTHORIZATION="Bearer inventado")
        self.assertEqual(self.client.get("/api/torneos/").status_code, status.HTTP_401_UNAUTHORIZED)


class DespachoTest(BaseAPITest):
    def test_iniciar_llama_a_las_mesas_libres(self):
        torneo = self.crear_torneo("Ajedrez rápido")
        jugadores = self.inscribir_nuevos(torneo, "A", "B", "C", "D")
        llegar(*jugadores)

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        estados = sorted(torneo.partidas.values_list("estado", flat=True))
        self.assertEqual(estados, ["llamada", "llamada"])
        mesas = set(torneo.partidas.values_list("espacio_id", flat=True))
        self.assertEqual(mesas, {self.mesa1.pk, self.mesa2.pk})

    def test_al_terminar_una_partida_se_llama_la_siguiente(self):
        self.mesa2.activo = False
        self.mesa2.save()
        torneo = self.crear_torneo("Liga", formato=Torneo.Formato.POR_PUNTOS)
        llegar(*self.inscribir_nuevos(torneo, "A", "B", "C", "D"))
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")

        llamada = torneo.partidas.get(estado=Partida.Estado.LLAMADA)
        esperando = torneo.partidas.get(estado=Partida.Estado.PENDIENTE)
        self.jugar(llamada, self.mesa1, llamada.jugador_a)

        esperando.refresh_from_db()
        self.assertEqual(esperando.estado, Partida.Estado.LLAMADA)
        self.assertEqual(esperando.espacio, self.mesa1)

    def test_espera_a_que_lleguen_los_jugadores(self):
        torneo = self.crear_torneo("Ajedrez rápido")
        a, b = self.inscribir_nuevos(torneo, "Ana", "Beto")
        llegar(a)
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        (partida,) = torneo.partidas.all()
        self.assertEqual(partida.estado, Partida.Estado.PENDIENTE)

        panel = self.client.get(f"/api/eventos/{self.evento.pk}/panel/").data
        self.assertIn("Beto", panel["cola"][0]["motivo"])

        # Beto llega por la puerta: se llama sola
        b.check_in = False
        b.save()
        respuesta = self.client.post(
            f"/api/eventos/{self.evento.pk}/registrar_ingreso/", {"participante": b.participante_id},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertEqual(len(respuesta.data["llamadas"]), 1)

    def test_sin_despacho_automatico_se_llama_a_mano(self):
        self.evento.despacho_automatico = False
        self.evento.save()
        torneo = self.crear_torneo("Ajedrez rápido")
        llegar(*self.inscribir_nuevos(torneo, "A", "B"))
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        (partida,) = torneo.partidas.all()
        self.assertEqual(partida.estado, Partida.Estado.PENDIENTE)

        respuesta = self.client.post(f"/api/eventos/{self.evento.pk}/despachar/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(len(respuesta.data["llamadas"]), 1)


class PareosPorPuntosTest(BaseAPITest):
    def test_tres_rondas_sin_repetir_rival_y_cierre_solo(self):
        torneo = self.crear_torneo("Liga", formato=Torneo.Formato.POR_PUNTOS)
        torneo.rondas_totales = 3
        torneo.save()
        self.inscribir_nuevos(torneo, "A", "B", "C", "D")
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")

        cruces = set()
        for ronda in (1, 2, 3):
            partidas = list(torneo.partidas.filter(ronda=ronda))
            self.assertEqual(len(partidas), 2)
            for partida in partidas:
                par = frozenset((partida.jugador_a_id, partida.jugador_b_id))
                self.assertNotIn(par, cruces)
                cruces.add(par)
                self.jugar(partida, self.mesa1, partida.jugador_a)
            respuesta = self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
            self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)

        self.assertEqual(respuesta.data["estado"], "finalizado")
        self.assertIsNotNone(respuesta.data["campeon"])

    def test_con_impares_el_bye_rota(self):
        torneo = self.crear_torneo("Liga", formato=Torneo.Formato.POR_PUNTOS)
        self.inscribir_nuevos(torneo, "A", "B", "C")
        self.client.post(f"/api/torneos/{torneo.pk}/iniciar/")
        con_bye = []
        for ronda in (1, 2):
            bye = torneo.partidas.get(ronda=ronda, jugador_b__isnull=True)
            con_bye.append(bye.jugador_a_id)
            partida = torneo.partidas.get(ronda=ronda, jugador_b__isnull=False)
            self.jugar(partida, self.mesa1, partida.jugador_a)
            self.client.post(f"/api/torneos/{torneo.pk}/siguiente_ronda/")
        self.assertNotEqual(con_bye[0], con_bye[1])

    def test_rondas_totales_solo_en_por_puntos(self):
        respuesta = self.client.post(
            "/api/torneos/",
            {"evento": self.evento.pk, "disciplina": self.ajedrez.pk, "nombre": "Copa",
             "formato": "eliminacion_directa", "cupo_maximo": 8, "rondas_totales": 3},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("rondas_totales", respuesta.data)


class PanelYJuezTest(BaseAPITest):
    def test_panel_dice_el_siguiente_paso(self):
        abierto = self.crear_torneo("Ajedrez rápido")
        self.inscribir_nuevos(abierto, "A", "B")
        respuesta = self.client.get(f"/api/eventos/{self.evento.pk}/panel/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        for clave in ("resumen", "torneos", "mesas", "cola"):
            self.assertIn(clave, respuesta.data)
        (fila,) = respuesta.data["torneos"]
        self.assertEqual(fila["siguiente"]["accion"], "iniciar")
        self.assertEqual(respuesta.data["resumen"]["mesas_libres"], 2)

    def test_trabajo_del_juez(self):
        ranking = self.crear_torneo("Cubo", formato=Torneo.Formato.POR_MARCA, disciplina=self.cubo,
                                    clasifican=2, estado=Torneo.Estado.EN_CURSO, ronda=1)
        ana, beto = self.inscribir_nuevos(ranking, "Ana", "Beto")
        self.intento(ana, 1, 1000)

        respuesta = self.client.get(f"/api/eventos/{self.evento.pk}/trabajo_juez/")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        (estacion,) = respuesta.data["estaciones"]
        # Beto no ha hecho ningún intento: es el siguiente
        self.assertEqual(estacion["competidores"][0]["participante_nombre"], "Beto")
        self.assertEqual(estacion["marca"]["intentos"], 5)
        self.assertEqual(estacion["competidores"][1]["intentos"][0]["texto"], "10.00")


class InscripcionMasivaEIngresoTest(BaseAPITest):
    def test_inscribir_a_varios(self):
        torneo = self.crear_torneo("Ajedrez rápido", cupo=2)
        ana, beto, carla = (self.crear_participante(n) for n in ("Ana", "Beto", "Carla"))
        juez = self.crear_participante("Juez", rol=Participante.Rol.JUEZ)

        respuesta = self.client.post(
            f"/api/torneos/{torneo.pk}/inscribir/",
            {"participantes": [ana.pk, beto.pk, juez.pk, carla.pk, ana.pk]},
            format="json",
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        resultado = {fila["participante"]: fila["ok"] for fila in respuesta.data["detalle"]}
        # Carla no entra: el cupo es 2. El juez no juega. Ana va una sola vez.
        self.assertEqual(resultado, {ana.pk: True, beto.pk: True, juez.pk: False, carla.pk: False})

        respuesta = self.client.post(f"/api/torneos/{torneo.pk}/inscribir/", {"participantes": []}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_anular_un_ingreso(self):
        torneo = self.crear_torneo("Ajedrez rápido")
        ana = self.crear_participante("Ana")
        self.inscribir(torneo, ana, estado=Inscripcion.Estado.PENDIENTE)
        url = f"/api/eventos/{self.evento.pk}/"
        self.client.post(url + "registrar_ingreso/", {"participante": ana.pk}, format="json")

        respuesta = self.client.post(url + "anular_ingreso/", {"participante": ana.pk}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK, respuesta.data)
        self.assertFalse(Inscripcion.objects.get(participante=ana).check_in)
        # Ya no tiene ingreso que anular
        respuesta = self.client.post(url + "anular_ingreso/", {"participante": ana.pk}, format="json")
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
