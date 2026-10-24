import re
import unicodedata


def normalizar_texto(valor):
    """Clave de comparación: sin tildes, MAYÚSCULAS, sin espacios sobrantes.

    'Auxiliar ', 'auxiliar' y 'AUXILIAR' dan la misma clave.
    """
    sin_tildes = unicodedata.normalize('NFKD', valor or '')
    sin_tildes = ''.join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', sin_tildes).strip().upper()


def normalizar_documento(valor):
    """Número de documento sin puntos, guiones ni espacios, en mayúsculas.

    '1.234.567', '1234567' y ' 1234567 ' dan lo mismo; los pasaportes con letras también.
    Acepta str e int (el Excel entrega las cédulas como int). Rechaza float: pasar por
    float pierde dígitos y deja '1234567.0'.
    """
    if isinstance(valor, float):
        raise ValueError('cédula llegó como float; conviértela a int antes')
    if valor is None:
        return ''
    return re.sub(r'[\s.\-]', '', str(valor)).upper()
