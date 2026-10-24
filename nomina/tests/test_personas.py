from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from nomina.fields import enmascarar
from nomina.models import Banco, CuentaBancaria, Persona

CLAVES = dict(FERNET_KEYS=[Fernet.generate_key().decode()], DOCUMENTO_HMAC_KEY='clave-de-prueba')
CEDULA = '80123456'
CUENTA = '9876543210'


def leer_columna_cruda(tabla, columna):
    with connection.cursor() as cursor:
        cursor.execute(f'SELECT {columna} FROM {tabla}')
        return [fila[0] for fila in cursor.fetchall()]


class EnmascararTests(SimpleTestCase):
    def test_enmascarar(self):
        self.assertEqual(enmascarar('9876543210'), '****3210')
        self.assertEqual(enmascarar('1234'), '****')
        self.assertEqual(enmascarar('12'), '****')
        self.assertEqual(enmascarar(''), '')
        self.assertEqual(enmascarar(None), '')


@override_settings(**CLAVES)
class PersonaTests(TestCase):
    def crear(self, numero=CEDULA, tipo='CC', nombre='Ana Pérez'):
        return Persona.objects.create(tipo_documento=tipo, numero_documento=numero, nombre_completo=nombre)

    def test_guarda_el_documento_normalizado_y_su_huella(self):
        persona = self.crear('80.123.456')
        persona.refresh_from_db()
        self.assertEqual(persona.numero_documento, CEDULA)
        self.assertEqual(len(persona.documento_hash), 64)

    def test_acepta_documento_int(self):
        self.assertEqual(self.crear(80123456).numero_documento, CEDULA)

    def test_documento_repetido_con_otro_formato_choca(self):
        self.crear('1.234.567')
        for variante in ('1234567', ' 1234567 ', 1234567):
            with self.subTest(variante=variante), transaction.atomic():
                with self.assertRaises(IntegrityError):
                    self.crear(variante, nombre='Otra')

    def test_mismo_numero_con_otro_tipo_es_otra_persona(self):
        self.crear('1234567', tipo='CC')
        self.crear('1234567', tipo='CE', nombre='Extranjero')
        self.assertEqual(Persona.objects.count(), 2)

    def test_rechaza_documento_vacio(self):
        for vacio in ('', '   ', ' . - ', None):
            with self.subTest(vacio=vacio):
                with self.assertRaisesMessage(ValidationError, 'El número de documento es obligatorio.'):
                    self.crear(vacio)
        self.assertEqual(Persona.objects.count(), 0)

    def test_full_clean_rechaza_vacio_y_repetido(self):
        self.crear('1234567')
        with self.assertRaisesMessage(ValidationError, 'obligatorio'):
            Persona(tipo_documento='CC', numero_documento='', nombre_completo='X').full_clean()
        with self.assertRaisesMessage(ValidationError, 'Ya existe una persona'):
            Persona(tipo_documento='CC', numero_documento='1.234.567', nombre_completo='X').full_clean()

    def test_full_clean_no_choca_consigo_misma(self):
        self.crear('1234567').full_clean()

    def test_str_no_incluye_el_documento(self):
        self.assertNotIn(CEDULA, str(self.crear()))

    def test_en_la_bd_el_documento_es_ilegible_tambien_en_el_historico(self):
        self.crear()
        for tabla in ('nomina_persona', 'nomina_historicalpersona'):
            with self.subTest(tabla=tabla):
                (crudo,) = leer_columna_cruda(tabla, 'numero_documento')
                self.assertTrue(crudo.startswith('gAAAA'))
                self.assertNotIn(CEDULA, crudo)

    def test_crea_registro_de_historia(self):
        persona = self.crear()
        persona.nombre_completo = 'Ana María Pérez'
        persona.save()
        self.assertEqual(persona.history.count(), 2)


@override_settings(**CLAVES)
class CuentaBancariaTests(TestCase):
    def setUp(self):
        self.persona = Persona.objects.create(
            tipo_documento='CC', numero_documento=CEDULA, nombre_completo='Ana Pérez'
        )
        self.banco = Banco.objects.create(nombre='Bancolombia')

    def crear(self, numero=CUENTA):
        return CuentaBancaria.objects.create(
            persona=self.persona, banco=self.banco, tipo='AHORROS', numero=numero
        )

    def test_ida_y_vuelta_y_enmascarado(self):
        cuenta = self.crear()
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.numero, CUENTA)
        self.assertEqual(cuenta.numero_enmascarado(), '****3210')
        self.assertNotIn(CUENTA, str(cuenta))

    def test_conserva_ceros_a_la_izquierda(self):
        cuenta = self.crear('000123456')
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.numero, '000123456')

    def test_en_la_bd_el_numero_es_ilegible_tambien_en_el_historico(self):
        self.crear()
        for tabla in ('nomina_cuentabancaria', 'nomina_historicalcuentabancaria'):
            with self.subTest(tabla=tabla):
                (crudo,) = leer_columna_cruda(tabla, 'numero')
                self.assertTrue(crudo.startswith('gAAAA'))
                self.assertNotIn(CUENTA, crudo)

    def test_tipo_por_defecto_desconocido(self):
        cuenta = CuentaBancaria.objects.create(persona=self.persona, banco=self.banco, numero='1')
        self.assertEqual(cuenta.tipo, 'DESCONOCIDO')

    def test_no_se_puede_borrar_persona_ni_banco_con_cuentas(self):
        from django.db.models import ProtectedError
        self.crear()
        with self.assertRaises(ProtectedError):
            self.persona.delete()
        with self.assertRaises(ProtectedError):
            self.banco.delete()


@override_settings(**CLAVES)
class AdminPersonasTests(TestCase):
    """El admin nunca debe mostrar el número completo de cédula ni de cuenta."""

    def setUp(self):
        self.persona = Persona.objects.create(
            tipo_documento='CC', numero_documento=CEDULA, nombre_completo='Ana Pérez'
        )
        self.cuenta = CuentaBancaria.objects.create(
            persona=self.persona, banco=Banco.objects.create(nombre='Bancolombia'),
            tipo='AHORROS', numero=CUENTA,
        )
        self.persona.nombre_completo = 'Ana María Pérez'  # genera una segunda entrada de historia
        self.persona.save()
        self.cuenta.activa = False
        self.cuenta.save()
        admin_user = get_user_model().objects.create_superuser('admin', password='x')
        self.client.force_login(admin_user)

    def pagina(self, nombre, *args):
        respuesta = self.client.get(reverse(f'admin:{nombre}', args=args))
        self.assertEqual(respuesta.status_code, 200, nombre)
        return respuesta.content.decode()

    def test_ninguna_pagina_expone_el_numero_completo(self):
        paginas = [
            ('nomina_persona_changelist', ()),
            ('nomina_persona_change', (self.persona.pk,)),
            ('nomina_persona_history', (self.persona.pk,)),
            ('nomina_cuentabancaria_changelist', ()),
            ('nomina_cuentabancaria_change', (self.cuenta.pk,)),
            ('nomina_cuentabancaria_history', (self.cuenta.pk,)),
            ('nomina_cuentabancaria_add', ()),
        ]
        for nombre, args in paginas:
            with self.subTest(pagina=nombre):
                html = self.pagina(nombre, *args)
                self.assertNotIn(CEDULA, html)
                self.assertNotIn(CUENTA, html)

    def test_muestra_enmascarados(self):
        self.assertIn('****3456', self.pagina('nomina_persona_changelist'))
        self.assertIn('****3210', self.pagina('nomina_cuentabancaria_changelist'))
        self.assertIn('****3210', self.pagina('nomina_persona_change', self.persona.pk))

    def test_busqueda_por_cedula_con_cualquier_formato(self):
        for termino in ('80123456', '80.123.456', ' 80123456 '):
            with self.subTest(termino=termino):
                html = self.client.get(reverse('admin:nomina_persona_changelist'), {'q': termino}).content.decode()
                self.assertIn('Ana María Pérez', html)

    def test_busqueda_por_nombre_y_sin_resultados(self):
        url = reverse('admin:nomina_persona_changelist')
        self.assertIn('Ana María', self.client.get(url, {'q': 'María'}).content.decode())
        self.assertNotIn('Ana María', self.client.get(url, {'q': '99999999'}).content.decode())

    def test_editar_sin_numero_nuevo_conserva_el_actual(self):
        respuesta = self.client.post(
            reverse('admin:nomina_cuentabancaria_change', args=[self.cuenta.pk]),
            {'persona': self.persona.pk, 'banco': self.cuenta.banco_id, 'tipo': 'CORRIENTE',
             'numero_nuevo': '', 'activa': 'on'},
        )
        self.assertEqual(respuesta.status_code, 302)
        self.cuenta.refresh_from_db()
        self.assertEqual((self.cuenta.numero, self.cuenta.tipo), (CUENTA, 'CORRIENTE'))

    def test_editar_con_numero_nuevo_lo_reemplaza(self):
        self.client.post(
            reverse('admin:nomina_cuentabancaria_change', args=[self.cuenta.pk]),
            {'persona': self.persona.pk, 'banco': self.cuenta.banco_id, 'tipo': 'AHORROS',
             'numero_nuevo': '1112223334', 'activa': 'on'},
        )
        self.cuenta.refresh_from_db()
        self.assertEqual(self.cuenta.numero, '1112223334')

    def test_crear_exige_numero(self):
        respuesta = self.client.post(
            reverse('admin:nomina_cuentabancaria_add'),
            {'persona': self.persona.pk, 'banco': self.cuenta.banco_id, 'tipo': 'AHORROS',
             'numero_nuevo': '', 'activa': 'on'},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(CuentaBancaria.objects.count(), 1)

    def test_crear_persona_con_documento_repetido_da_error_claro_no_500(self):
        respuesta = self.client.post(
            reverse('admin:nomina_persona_add'),
            {'tipo_documento': 'CC', 'numero_nuevo': '80.123.456', 'nombre_completo': 'Otra',
             'cuentas-TOTAL_FORMS': 0, 'cuentas-INITIAL_FORMS': 0,
             'contratos-TOTAL_FORMS': 0, 'contratos-INITIAL_FORMS': 0},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe una persona')
        self.assertEqual(Persona.objects.count(), 1)
