from datetime import date

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase

from hospital.models import Trabajador
from hospital.servicios.personal.listados import CAMPOS_CONTACTO, obtener_contactos


def _trabajador(apellido, cedula, estatus="activo"):
    t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5, estatus=estatus)
    t.nombres, t.apellidos, t.cedula = "Ana", apellido, cedula
    t.save()
    return t


class ContactosTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_incluye_todos_los_estatus_por_apellido_y_solo_lo_necesario(self):
        _trabajador("Zapata", "11111111")
        _trabajador("Alvarez", "22222222", estatus="jubilado")
        contactos = obtener_contactos()
        self.assertEqual([c["apellidos"] for c in contactos], ["Alvarez", "Zapata"])
        self.assertEqual(set(contactos[0]), set(CAMPOS_CONTACTO))

    def test_un_cambio_se_ve_en_la_libreta(self):
        t = _trabajador("Zapata", "11111111")
        obtener_contactos()
        t.apellidos = "Blanco"
        t.save()
        with self.captureOnCommitCallbacks(execute=True):
            t.save()
        self.assertEqual([c["apellidos"] for c in obtener_contactos()], ["Blanco"])

    def test_pantalla_escapa_los_datos(self):
        _trabajador("</script><b>", "11111111")
        usuario = User.objects.create_user("a", password="x")
        usuario.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.client.force_login(usuario)
        respuesta = self.client.get("/mobile/contactos/", HTTP_USER_AGENT="Mozilla/5.0 (Linux; Android 13) Mobile")
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn(b"</script><b>", respuesta.content)
