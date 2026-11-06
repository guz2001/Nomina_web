from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from nomina.models import Concepto, Periodo

DEDUCCIONES = {'SALUD', 'PENSION', 'DESCUENTO'}
DEVENGOS = {
    'SALARIO', 'AUX_TRANSPORTE', 'HED', 'HEN', 'HDF', 'HEDDF', 'HENDF',
    'RN', 'RNDF', 'BONIFICACION', 'HONORARIOS', 'PRIMA',
}


class ConceptoTests(TestCase):
    def test_la_migracion_siembra_los_15_conceptos(self):
        self.assertEqual(Concepto.objects.count(), 15)
        self.assertEqual(
            set(Concepto.objects.filter(naturaleza='DEVENGO').values_list('codigo', flat=True)), DEVENGOS
        )
        self.assertEqual(
            set(Concepto.objects.filter(naturaleza='DEDUCCION').values_list('codigo', flat=True)), DEDUCCIONES
        )

    def test_codigo_unico(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Concepto.objects.create(codigo='SALARIO', nombre='Otro', naturaleza='DEVENGO')

    def test_concepto_nuevo(self):
        concepto = Concepto.objects.create(codigo='VIATICOS', nombre='Viáticos', naturaleza='DEVENGO')
        self.assertEqual(str(concepto), 'VIATICOS · Viáticos')


class PeriodoTests(TestCase):
    def test_valores_por_defecto(self):
        periodo = Periodo.objects.create(anio=2025, mes=3)
        self.assertEqual((periodo.tipo, periodo.estado), ('MENSUAL', 'ABIERTO'))

    def test_mismo_mes_con_distinto_tipo_es_valido(self):
        for tipo in ('MENSUAL', 'Q1', 'Q2'):
            Periodo.objects.create(anio=2025, mes=3, tipo=tipo)
        self.assertEqual(Periodo.objects.count(), 3)

    def test_periodo_repetido_choca(self):
        for tipo in ('MENSUAL', 'Q1'):
            Periodo.objects.create(anio=2025, mes=3, tipo=tipo)
            with self.subTest(tipo=tipo), transaction.atomic():
                with self.assertRaises(IntegrityError):
                    Periodo.objects.create(anio=2025, mes=3, tipo=tipo)

    def test_mes_fuera_de_rango_choca_en_la_bd(self):
        for mes in (0, 13):
            with self.subTest(mes=mes), transaction.atomic():
                with self.assertRaises(IntegrityError):
                    Periodo.objects.create(anio=2025, mes=mes)

    def test_full_clean_da_mensaje_claro(self):
        with self.assertRaisesMessage(ValidationError, 'entre 1 y 12'):
            Periodo(anio=2025, mes=13).full_clean()

    def test_str(self):
        self.assertEqual(str(Periodo(anio=2025, mes=3)), '2025-03')
        self.assertEqual(str(Periodo(anio=2025, mes=11, tipo='Q2')), '2025-11 Q2')

    def test_orden_mas_reciente_primero(self):
        Periodo.objects.create(anio=2025, mes=1)
        Periodo.objects.create(anio=2025, mes=2, tipo='Q1')
        Periodo.objects.create(anio=2025, mes=2, tipo='MENSUAL')
        self.assertEqual([str(p) for p in Periodo.objects.all()], ['2025-02', '2025-02 Q1', '2025-01'])
