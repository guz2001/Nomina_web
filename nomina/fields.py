import hashlib
import hmac

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.db import models

from .normalizacion import normalizar_documento


def _fernet():
    # La primera clave de FERNET_KEYS cifra; todas sirven para descifrar (rotación de claves).
    return MultiFernet([Fernet(k) for k in settings.FERNET_KEYS])


def huella_hmac(valor):
    """Huella determinista (HMAC-SHA256) de un texto ya normalizado.

    Sirve para unicidad y búsqueda exacta sin descifrar: Fernet da un resultado
    distinto en cada cifrado, así que no se puede comparar el valor cifrado.
    """
    return hmac.new(
        settings.DOCUMENTO_HMAC_KEY.encode(), valor.encode(), hashlib.sha256
    ).hexdigest()


def huella_documento(numero):
    """Única puerta para huellar una cédula: Persona.save() y el admin usan solo esta."""
    return huella_hmac(normalizar_documento(numero))


def enmascarar(texto):
    """'9876543210' → '****3210'. Si tiene 4 caracteres o menos no muestra ninguno."""
    texto = texto or ''
    if not texto:
        return ''
    return '****' + texto[-4:] if len(texto) > 4 else '****'


class CampoCifrado(models.TextField):
    """TextField que guarda el valor cifrado con Fernet y lo devuelve descifrado.

    Python ve texto plano; la BD solo ve 'gAAAA...'. Por eso no se puede filtrar
    por este campo (filter(numero='123') nunca coincide): para buscar se usa una huella.
    """

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None or value == '':
            return value
        return _fernet().encrypt(value.encode()).decode()

    def from_db_value(self, value, expression, connection):
        if value is None or value == '':
            return value
        # Si la clave no sirve lanza InvalidToken: mejor fallar que devolver basura.
        return _fernet().decrypt(value.encode()).decode()
