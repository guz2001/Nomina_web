from cryptography.fernet import Fernet, InvalidToken
from django.test import SimpleTestCase, override_settings

from nomina.fields import CampoCifrado, huella_documento, huella_hmac
from nomina.normalizacion import normalizar_documento

CLAVE_A = Fernet.generate_key().decode()
CLAVE_B = Fernet.generate_key().decode()


@override_settings(FERNET_KEYS=[CLAVE_A])
class CampoCifradoTests(SimpleTestCase):
    def setUp(self):
        self.campo = CampoCifrado()

    def cifrar(self, valor):
        return self.campo.get_prep_value(valor)

    def descifrar(self, valor):
        return self.campo.from_db_value(valor, None, None)

    def test_ida_y_vuelta(self):
        self.assertEqual(self.descifrar(self.cifrar('0123456789')), '0123456789')

    def test_la_bd_recibe_texto_ilegible_y_distinto_cada_vez(self):
        a, b = self.cifrar('0123456789'), self.cifrar('0123456789')
        self.assertTrue(a.startswith('gAAAA'))
        self.assertNotIn('0123456789', a)
        self.assertNotEqual(a, b)

    def test_none_y_vacio_pasan_sin_cifrar(self):
        self.assertIsNone(self.cifrar(None))
        self.assertEqual(self.cifrar(''), '')
        self.assertIsNone(self.descifrar(None))
        self.assertEqual(self.descifrar(''), '')

    def test_rotacion_de_claves(self):
        guardado = self.cifrar('42')
        with override_settings(FERNET_KEYS=[CLAVE_B, CLAVE_A]):
            self.assertEqual(self.descifrar(guardado), '42')
        with override_settings(FERNET_KEYS=[CLAVE_B]):
            with self.assertRaises(InvalidToken):
                self.descifrar(guardado)


@override_settings(DOCUMENTO_HMAC_KEY='clave-de-prueba')
class HuellaTests(SimpleTestCase):
    def test_huella_hmac_es_determinista_de_64_caracteres(self):
        self.assertEqual(huella_hmac('123'), huella_hmac('123'))
        self.assertEqual(len(huella_hmac('123')), 64)

    def test_huella_hmac_depende_de_la_clave(self):
        with override_settings(DOCUMENTO_HMAC_KEY='otra-clave'):
            otra = huella_hmac('123')
        self.assertNotEqual(huella_hmac('123'), otra)

    def test_normalizar_documento(self):
        self.assertEqual(normalizar_documento('1.234.567'), '1234567')
        self.assertEqual(normalizar_documento(' ab-123 '), 'AB123')
        self.assertEqual(normalizar_documento(None), '')

    def test_normalizar_documento_acepta_int(self):
        self.assertEqual(normalizar_documento(1234567), '1234567')
        self.assertEqual(huella_documento(1234567), huella_documento('1.234.567'))

    def test_normalizar_documento_rechaza_float(self):
        for valor in (1234567.0, 1.234567e6):
            with self.subTest(valor=valor):
                with self.assertRaisesMessage(
                    ValueError, 'cédula llegó como float; conviértela a int antes'
                ):
                    normalizar_documento(valor)
        with self.assertRaises(ValueError):
            huella_documento(1234567.0)

    def test_variantes_del_mismo_documento_dan_la_misma_huella(self):
        esperada = huella_documento('1234567')
        for variante in ('1.234.567', ' 1234567 ', '1 234 567', '1-234-567'):
            with self.subTest(variante=variante):
                self.assertEqual(huella_documento(variante), esperada)

    def test_documentos_distintos_dan_huellas_distintas(self):
        self.assertNotEqual(huella_documento('1234567'), huella_documento('1234568'))
