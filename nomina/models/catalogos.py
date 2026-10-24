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
