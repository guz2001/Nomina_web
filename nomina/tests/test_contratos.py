from datetime import date

from cryptography.fernet import Fernet
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase, override_settings

from nomina.models import Cargo, Contrato, Persona

CLAVES = dict(FERNET_KEYS=[Fernet.generate_key().decode()], DOCUMENTO_HMAC_KEY='clave-de-prueba')


@override_settings(**CLAVES)
class ContratoTests(TestCase):
    def setUp(self):
        self.persona = Persona.objects.create(
            tipo_documento='CC', numero_documento='80123456', nombre_completo='Ana Pérez'
        )
        self.cargo = Cargo.objects.create(nombre='Auxiliar')

    def crear(self, **extra):
        datos = dict(
            persona=self.persona, cargo=self.cargo, tipo_vinculacion='LABORAL',
            fecha_ingreso=date(2025, 1, 15),
        )
        return Contrato.objects.create(**{**datos, **extra})

    def test_contrato_vigente_no_tiene_retiro(self):
        contrato = self.crear()
        self.assertIsNone(contrato.fecha_retiro)
        self.assertEqual(contrato.observacion_retiro, '')

    def test_retiro_el_mismo_dia_o_posterior_es_valido(self):
        self.crear(fecha_retiro=date(2025, 1, 15))
        self.crear(
            fecha_ingreso=date(2025, 2, 1), fecha_retiro=date(2025, 6, 30), tipo_vinculacion='PRESTACION'
        )

    def test_retiro_anterior_al_ingreso_choca_en_la_bd(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self.crear(fecha_retiro=date(2025, 1, 14))

    def test_full_clean_da_mensaje_claro(self):
        contrato = Contrato(
            persona=self.persona, cargo=self.cargo, tipo_vinculacion='LABORAL',
            fecha_ingreso=date(2025, 1, 15), fecha_retiro=date(2024, 12, 31),
        )
        with self.assertRaisesMessage(ValidationError, 'no puede ser anterior'):
            contrato.full_clean()

    def test_tipo_vinculacion_invalido_no_pasa_full_clean(self):
        contrato = Contrato(
            persona=self.persona, cargo=self.cargo, tipo_vinculacion='OTRO',
            fecha_ingreso=date(2025, 1, 15),
        )
        with self.assertRaises(ValidationError):
            contrato.full_clean()

    def test_una_persona_puede_tener_varios_contratos(self):
        self.crear(fecha_retiro=date(2025, 3, 1))
        self.crear(fecha_ingreso=date(2025, 6, 1))
        self.assertEqual(self.persona.contratos.count(), 2)

    def test_no_se_puede_borrar_persona_ni_cargo_con_contratos(self):
        self.crear()
        with self.assertRaises(ProtectedError):
            self.persona.delete()
        with self.assertRaises(ProtectedError):
            self.cargo.delete()

    def test_registra_historia_al_registrar_el_retiro(self):
        contrato = self.crear()
        contrato.fecha_retiro = date(2025, 8, 1)
        contrato.observacion_retiro = 'Renuncia voluntaria'
        contrato.save()
        self.assertEqual(contrato.history.count(), 2)
        self.assertEqual(contrato.history.first().observacion_retiro, 'Renuncia voluntaria')

    def test_str(self):
        self.assertEqual(str(self.crear()), 'Ana Pérez · Auxiliar (Laboral)')


@override_settings(**CLAVES)
class UnContratoVigenteTests(TestCase):
    def setUp(self):
        self.persona = Persona.objects.create(
            tipo_documento='CC', numero_documento='80123456', nombre_completo='Ana Pérez'
        )
        self.otra = Persona.objects.create(
            tipo_documento='CC', numero_documento='52999888', nombre_completo='Luis Gómez'
        )
        self.cargo = Cargo.objects.create(nombre='Auxiliar')

    def nuevo(self, ingreso, retiro=None, persona=None):
        return Contrato(
            persona=persona or self.persona, cargo=self.cargo, tipo_vinculacion='LABORAL',
            fecha_ingreso=ingreso, fecha_retiro=retiro,
        )

    def crear(self, ingreso, retiro=None, persona=None):
        contrato = self.nuevo(ingreso, retiro, persona)
        contrato.save()
        return contrato

    # --- un solo vigente ---
    def test_segundo_vigente_choca_en_la_bd(self):
        self.crear(date(2025, 1, 1))
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self.crear(date(2026, 1, 1))

    def test_segundo_vigente_da_un_solo_mensaje_claro(self):
        self.crear(date(2025, 1, 1))
        with self.assertRaises(ValidationError) as error:
            self.nuevo(date(2026, 1, 1)).full_clean()
        self.assertEqual(len(error.exception.messages), 1)
        self.assertIn('ya tiene un contrato vigente', error.exception.messages[0])

    def test_vigentes_de_personas_distintas_conviven(self):
        self.crear(date(2025, 1, 1))
        self.crear(date(2025, 1, 1), persona=self.otra)

    def test_cerrar_el_anterior_permite_un_nuevo_vigente(self):
        anterior = self.crear(date(2025, 1, 1))
        anterior.fecha_retiro = date(2025, 12, 31)
        anterior.save()
        self.nuevo(date(2026, 1, 1)).full_clean()

    # --- solapamiento ---
    def test_solapamientos_son_rechazados(self):
        self.crear(date(2025, 1, 1), date(2025, 6, 30))
        casos = {
            'empieza antes de que termine el anterior': (date(2025, 6, 1), date(2025, 12, 31)),
            'queda dentro': (date(2025, 2, 1), date(2025, 3, 1)),
            'contiene al anterior': (date(2024, 12, 1), date(2025, 12, 1)),
            'termina cuando empieza el anterior': (date(2024, 6, 1), date(2025, 1, 1)),
            'empieza el mismo día del retiro': (date(2025, 6, 30), date(2025, 12, 31)),
            'vigente que empieza antes del retiro': (date(2025, 6, 1), None),
        }
        for nombre, (ingreso, retiro) in casos.items():
            with self.subTest(caso=nombre):
                with self.assertRaisesMessage(ValidationError, 'se solapan'):
                    self.nuevo(ingreso, retiro).full_clean()

    def test_cerrado_que_toca_a_un_vigente_es_rechazado(self):
        self.crear(date(2025, 6, 1))  # vigente
        with self.assertRaisesMessage(ValidationError, 'se solapan'):
            self.nuevo(date(2025, 1, 1), date(2025, 6, 1)).full_clean()
        with self.assertRaisesMessage(ValidationError, 'se solapan'):
            self.nuevo(date(2025, 1, 1), date(2025, 12, 1)).full_clean()

    def test_contratos_consecutivos_son_validos(self):
        self.crear(date(2025, 1, 1), date(2025, 6, 30))
        self.nuevo(date(2025, 7, 1), date(2025, 12, 31)).full_clean()
        self.nuevo(date(2025, 7, 1)).full_clean()  # vigente justo después
        self.nuevo(date(2024, 1, 1), date(2024, 12, 31)).full_clean()  # anterior en el tiempo

    def test_mismas_fechas_en_otra_persona_no_se_solapan(self):
        self.crear(date(2025, 1, 1), date(2025, 6, 30))
        self.nuevo(date(2025, 1, 1), date(2025, 6, 30), persona=self.otra).full_clean()

    def test_un_contrato_no_se_solapa_consigo_mismo(self):
        contrato = self.crear(date(2025, 1, 1), date(2025, 6, 30))
        contrato.observacion_retiro = 'Fin de obra'
        contrato.full_clean()
        vigente = self.crear(date(2025, 7, 1))
        vigente.full_clean()

    def test_sin_persona_no_revienta_clean(self):
        contrato = Contrato(cargo=self.cargo, tipo_vinculacion='LABORAL', fecha_ingreso=date(2025, 1, 1))
        with self.assertRaises(ValidationError) as error:
            contrato.full_clean()
        self.assertIn('persona', error.exception.message_dict)
