from django.db import models


class Periodo(models.Model):
    class Tipo(models.TextChoices):
        MENSUAL = 'MENSUAL', 'Mensual'
        Q1 = 'Q1', 'Primera quincena'
        Q2 = 'Q2', 'Segunda quincena'

    class Estado(models.TextChoices):
        ABIERTO = 'ABIERTO', 'Abierto'
        CERRADO = 'CERRADO', 'Cerrado'

    anio = models.PositiveSmallIntegerField('año')
    mes = models.PositiveSmallIntegerField()
    tipo = models.CharField(max_length=7, choices=Tipo.choices, default=Tipo.MENSUAL)
    estado = models.CharField(max_length=7, choices=Estado.choices, default=Estado.ABIERTO)

    class Meta:
        ordering = ['-anio', '-mes', 'tipo']
        constraints = [
            models.UniqueConstraint(fields=['anio', 'mes', 'tipo'], name='periodo_unico'),
            models.CheckConstraint(
                condition=models.Q(mes__gte=1, mes__lte=12),
                name='periodo_mes_valido',
                violation_error_message='El mes debe estar entre 1 y 12.',
            ),
        ]

    def __str__(self):
        base = f'{self.anio}-{self.mes:02d}'
        return base if self.tipo == self.Tipo.MENSUAL else f'{base} {self.tipo}'
