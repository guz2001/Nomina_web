from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase

from nomina.models import Banco, Cargo
from nomina.normalizacion import normalizar_texto


class NormalizarTextoTests(SimpleTestCase):
    def test_quita_tildes_espacios_y_pasa_a_mayusculas(self):
        self.assertEqual(normalizar_texto('  Supervisión   de  área '), 'SUPERVISION DE AREA')

    def test_vacio_y_none(self):
        self.assertEqual(normalizar_texto(''), '')
        self.assertEqual(normalizar_texto(None), '')


class CatalogosTests(TestCase):
    def test_cargo_guarda_nombre_normalizado(self):
        cargo = Cargo.objects.create(nombre='Auxiliar  Contable ')
        self.assertEqual(cargo.nombre, 'Auxiliar Contable')
        self.assertEqual(cargo.nombre_normalizado, 'AUXILIAR CONTABLE')

    def test_cargo_variantes_chocan(self):
        Cargo.objects.create(nombre='Auxiliar')
        for variante in ('auxiliar', 'AUXILIAR ', 'Auxiliár'):
            with self.subTest(variante=variante), transaction.atomic():
                with self.assertRaises(IntegrityError):
                    Cargo.objects.create(nombre=variante)

    def test_banco_variantes_chocan(self):
        Banco.objects.create(nombre='Bancolombia')
        with self.assertRaises(IntegrityError):
            Banco.objects.create(nombre='  bancolombia  ')

    def test_cargo_activo_por_defecto(self):
        self.assertTrue(Cargo.objects.create(nombre='Conductor').activo)
