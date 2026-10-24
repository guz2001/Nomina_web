from django.core.exceptions import ValidationError
from django.db import models
from simple_history.models import HistoricalRecords

from nomina.fields import CampoCifrado, enmascarar, huella_documento
from nomina.normalizacion import normalizar_documento

from .catalogos import Banco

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
