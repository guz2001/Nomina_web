from django.core.exceptions import ValidationError
from django.db import models
from simple_history.models import HistoricalRecords

from nomina.fields import CampoCifrado, enmascarar, huella_documento
from nomina.normalizacion import normalizar_documento

from .catalogos import Banco, Cargo

DOCUMENTO_VACIO = 'El número de documento es obligatorio.'


class Persona(models.Model):
    class TipoDocumento(models.TextChoices):
        CC = 'CC', 'Cédula de ciudadanía'
        CE = 'CE', 'Cédula de extranjería'
        TI = 'TI', 'Tarjeta de identidad'
        PA = 'PA', 'Pasaporte'
        PEP = 'PEP', 'Permiso especial de permanencia'
        PPT = 'PPT', 'Permiso por protección temporal'
        NIT = 'NIT', 'NIT'

    tipo_documento = models.CharField(max_length=3, choices=TipoDocumento.choices)
    numero_documento = CampoCifrado()
    # Huella HMAC del documento normalizado: da la unicidad y la búsqueda sin descifrar
    documento_hash = models.CharField(max_length=64, editable=False)
    nombre_completo = models.CharField(max_length=200)

    history = HistoricalRecords()

    class Meta:
        ordering = ['nombre_completo']
        constraints = [
            models.UniqueConstraint(
                fields=['tipo_documento', 'documento_hash'], name='persona_documento_unico'
            ),
        ]

    def __str__(self):
        # Nunca el documento: los __str__ terminan en logs y mensajes de error
        return self.nombre_completo

    def documento_enmascarado(self):
        return enmascarar(self.numero_documento)

    def clean(self):
        numero = normalizar_documento(self.numero_documento)
        if not numero:
            raise ValidationError(DOCUMENTO_VACIO, code='documento_vacio')
        repetida = Persona.objects.filter(
            tipo_documento=self.tipo_documento, documento_hash=huella_documento(numero)
        ).exclude(pk=self.pk)
        if repetida.exists():
            raise ValidationError(
                'Ya existe una persona con ese tipo y número de documento.', code='documento_repetido'
            )

    def save(self, *args, **kwargs):
        numero = normalizar_documento(self.numero_documento)
        if not numero:
            raise ValidationError(DOCUMENTO_VACIO, code='documento_vacio')
        self.numero_documento = numero
        self.documento_hash = huella_documento(numero)
        super().save(*args, **kwargs)


class CuentaBancaria(models.Model):
    class Tipo(models.TextChoices):
        AHORROS = 'AHORROS', 'Ahorros'
        CORRIENTE = 'CORRIENTE', 'Corriente'
        DESCONOCIDO = 'DESCONOCIDO', 'Desconocido'

    persona = models.ForeignKey(Persona, on_delete=models.PROTECT, related_name='cuentas')
    banco = models.ForeignKey(Banco, on_delete=models.PROTECT, related_name='cuentas')
    tipo = models.CharField(max_length=11, choices=Tipo.choices, default=Tipo.DESCONOCIDO)
    # Texto, no número: el Excel mezcla int y str y hay ceros a la izquierda
    numero = CampoCifrado()
    activa = models.BooleanField(default=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['persona__nombre_completo', 'banco__nombre_normalizado']

    def __str__(self):
        return f'{self.persona} · {self.banco} {self.numero_enmascarado()}'

    def numero_enmascarado(self):
        return enmascarar(self.numero)


class Contrato(models.Model):
    class TipoVinculacion(models.TextChoices):
        LABORAL = 'LABORAL', 'Laboral'
        PRESTACION = 'PRESTACION', 'Prestación de servicios'

    persona = models.ForeignKey(Persona, on_delete=models.PROTECT, related_name='contratos')
    cargo = models.ForeignKey(Cargo, on_delete=models.PROTECT, related_name='contratos')
    tipo_vinculacion = models.CharField(max_length=10, choices=TipoVinculacion.choices)
    fecha_ingreso = models.DateField()
    fecha_retiro = models.DateField(null=True, blank=True)
    observacion_retiro = models.TextField(blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['persona__nombre_completo', '-fecha_ingreso']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(fecha_retiro__isnull=True)
                | models.Q(fecha_retiro__gte=models.F('fecha_ingreso')),
                name='contrato_retiro_posterior_a_ingreso',
                violation_error_message='La fecha de retiro no puede ser anterior a la de ingreso.',
            ),
            # Un solo contrato vigente (sin fecha de retiro) por persona
            models.UniqueConstraint(
                fields=['persona'],
                condition=models.Q(fecha_retiro__isnull=True),
                name='contrato_unico_vigente_por_persona',
                violation_error_message=(
                    'La persona ya tiene un contrato vigente; registra primero la fecha de '
                    'retiro del anterior.'
                ),
            ),
        ]

    def __str__(self):
        return f'{self.persona} · {self.cargo} ({self.get_tipo_vinculacion_display()})'

    def clean(self):
        if self.persona_id is None or self.fecha_ingreso is None:
            return  # clean_fields ya reporta los campos obligatorios

        # Dos contratos se solapan si cada uno empieza antes de que el otro termine
        # (fechas inclusivas; sin fecha de retiro = abierto). Consecutivos: ingreso > retiro anterior.
        otros = Contrato.objects.filter(persona_id=self.persona_id).exclude(pk=self.pk)
        if self.fecha_retiro is None:
            # Vigente contra vigente ya lo rechaza contrato_unico_vigente_por_persona;
            # se omite aquí para no mostrar dos mensajes por lo mismo.
            otros = otros.filter(fecha_retiro__isnull=False)
        solapados = otros.filter(
            models.Q(fecha_retiro__isnull=True) | models.Q(fecha_retiro__gte=self.fecha_ingreso)
        )
        if self.fecha_retiro is not None:
            solapados = solapados.filter(fecha_ingreso__lte=self.fecha_retiro)
        if solapados.exists():
            raise ValidationError(
                'Las fechas se solapan con otro contrato de la misma persona.',
                code='contrato_solapado',
            )
