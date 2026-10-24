import re
import unicodedata


def normalizar_texto(valor):
    """Clave de comparación: sin tildes, MAYÚSCULAS, sin espacios sobrantes.

    'Auxiliar ', 'auxiliar' y 'AUXILIAR' dan la misma clave.
    """
    sin_tildes = unicodedata.normalize('NFKD', valor or '')
    sin_tildes = ''.join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', sin_tildes).strip().upper()
