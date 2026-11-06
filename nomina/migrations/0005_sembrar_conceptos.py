from django.db import migrations

# Catálogo de conceptos (no son valores legales: esos viven en ParametroLegal).
# Las naturalezas van como texto: una migración no debe importar los choices del modelo actual.
CONCEPTOS = [
    ('SALARIO', 'Salario', 'DEVENGO'),
    ('AUX_TRANSPORTE', 'Auxilio de transporte', 'DEVENGO'),
    ('HED', 'Hora extra diurna', 'DEVENGO'),
    ('HEN', 'Hora extra nocturna', 'DEVENGO'),
    ('HDF', 'Hora dominical/festiva', 'DEVENGO'),
    ('HEDDF', 'Hora extra diurna dominical/festiva', 'DEVENGO'),
    ('HENDF', 'Hora extra nocturna dominical/festiva', 'DEVENGO'),
    ('RN', 'Recargo nocturno', 'DEVENGO'),
    ('RNDF', 'Recargo nocturno dominical/festivo', 'DEVENGO'),
    ('BONIFICACION', 'Bonificación', 'DEVENGO'),
    ('HONORARIOS', 'Honorarios', 'DEVENGO'),
    ('PRIMA', 'Prima de servicios', 'DEVENGO'),
    ('SALUD', 'Aporte a salud', 'DEDUCCION'),
    ('PENSION', 'Aporte a pensión', 'DEDUCCION'),
    ('DESCUENTO', 'Descuento', 'DEDUCCION'),
]


def sembrar_conceptos(apps, schema_editor):
    Concepto = apps.get_model('nomina', 'Concepto')
    for codigo, nombre, naturaleza in CONCEPTOS:
        # get_or_create: si alguien ya creó el código a mano, no se pisa
        Concepto.objects.get_or_create(
            codigo=codigo, defaults={'nombre': nombre, 'naturaleza': naturaleza}
        )


def quitar_conceptos(apps, schema_editor):
    Concepto = apps.get_model('nomina', 'Concepto')
    Concepto.objects.filter(codigo__in=[c[0] for c in CONCEPTOS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('nomina', '0004_concepto_periodo'),
    ]

    operations = [
        migrations.RunPython(sembrar_conceptos, quitar_conceptos),
    ]
