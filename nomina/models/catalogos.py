from django.db import models

from nomina.normalizacion import normalizar_texto


class CatalogoNormalizado(models.Model):
    """Base para catálogos cuyo nombre se compara sin tildes, mayúsculas ni espacios."""

    nombre = models.CharField(max_length=100)
    nombre_normalizado = models.CharField(max_length=100, unique=True, editable=False)

    class Meta:
        abstract = True
        ordering = ['nombre_normalizado']

    def save(self, *args, **kwargs):
        self.nombre = ' '.join(self.nombre.split())
        self.nombre_normalizado = normalizar_texto(self.nombre)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Cargo(CatalogoNormalizado):
    activo = models.BooleanField(default=True)


class Banco(CatalogoNormalizado):
    pass


class Concepto(models.Model):
    """Tipo de línea de una liquidación. Cada concepto es una FILA, nunca una columna nueva."""

    class Naturaleza(models.TextChoices):
        DEVENGO = 'DEVENGO', 'Devengo'
        DEDUCCION = 'DEDUCCION', 'Deducción'

    # El código lo usan los cálculos y el importador: no se renombra una vez creado
    codigo = models.CharField(max_length=30, unique=True)
    nombre = models.CharField(max_length=100)
    naturaleza = models.CharField(max_length=9, choices=Naturaleza.choices)

    class Meta:
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'
