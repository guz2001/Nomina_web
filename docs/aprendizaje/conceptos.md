# Mapa de conceptos: Python y Django que YA usa el sistema

Semáforo: 🔴 no lo entiendo · 🟡 lo reconozco al leerlo · 🟢 lo puedo escribir sin ayuda.
Cambia el emoji tú mismo. La meta es tener todo en 🟢 antes de que el sistema entre a producción.

Ciclo por concepto (15-25 min): **encontrar → predecir → experimentar en el shell → romper → anotar → semáforo.**
- Shell de Python puro: `python3`
- Shell con el proyecto cargado: `podman compose exec web python manage.py shell`

## Nivel 1 · Python: datos y texto
| Concepto | Dónde verlo en el proyecto | Experimento en el shell | Estado |
|---|---|---|---|
| Métodos de str (`strip`, `split`, `join`, `upper`) | `nomina/normalizacion.py` · `normalizar_texto` | `' '.join('  a   b '.split())` | 🔴 |
| Truthiness y `valor or ''` | `normalizacion.py` · `normalizar_texto(None)` | `None or ''`, `'' or 'x'`, `bool('False')` | 🔴 |
| f-strings | `models/periodos.py` · `Periodo.__str__` | `mes = 3; f'{mes:02d}'` | 🔴 |
| List comprehension con `if` | `config/settings.py` · `ALLOWED_HOSTS`, `FERNET_KEYS` | `[h for h in 'a,,b'.split(',') if h]` | 🔴 |
| Generator en `join` | `normalizacion.py` · `''.join(c for c in ...)` | `''.join(c for c in 'abc' if c != 'b')` | 🔴 |
| `str` vs `bytes` (`encode` / `decode`) | `nomina/fields.py` · `CampoCifrado` | `'ñ'.encode()`, `b'abc'.decode()` | 🔴 |
| Desempaquetado de dict `{**a, **b}` | `tests/test_contratos.py` · `crear()` | `{**{'x': 1}, **{'x': 2, 'y': 3}}` | 🔴 |
| Desempaquetado de tupla `(x,) = ...` | `tests/test_personas.py` · `leer_columna_cruda` | `(a,) = [5]; (a,) = [5, 6]` ← ¿qué pasa? | 🔴 |

## Nivel 2 · Python: funciones, errores y módulos
| Concepto | Dónde verlo | Experimento | Estado |
|---|---|---|---|
| `isinstance` y validación de tipos | `normalizacion.py` · `normalizar_documento` (rechaza float) | `isinstance(1.0, float)`, `isinstance(True, int)` | 🔴 |
| `raise` y excepciones propias | `normalizar_documento` · `ValueError` | `raise ValueError('prueba')` | 🔴 |
| `os.environ[...]` vs `.get(...)` | `config/settings.py` | `import os; os.environ['NO_EXISTE']` vs `.get('NO_EXISTE', 'x')` | 🔴 |
| Paquetes, `__init__.py`, `__all__`, imports relativos | `nomina/models/__init__.py` | Quita un modelo de `__all__` en una rama y corre los tests | 🔴 |
| Context managers (`with`) | Tests · `with transaction.atomic():` | `with open('/etc/hostname') as f: print(f.read())` | 🔴 |
| Decoradores | `admin.py` · `@admin.register`; tests · `@override_settings` | Escribe un decorador que imprima "antes" y "después" | 🔴 |
| Función que devuelve una clase (closure) | `admin.py` · `formulario_solo_escritura` | Léela y explica qué recibe y qué devuelve | 🔴 |

## Nivel 3 · Python: clases
| Concepto | Dónde verlo | Experimento | Estado |
|---|---|---|---|
| Clase, atributos, métodos, `self` | `models/catalogos.py` · `Cargo` | `c = Cargo(nombre='X'); c.nombre` | 🔴 |
| Herencia y clase abstracta | `CatalogoNormalizado` → `Cargo`, `Banco` | `Cargo.__mro__` | 🔴 |
| Sobrescribir un método + `super()` | `CatalogoNormalizado.save()` | Quita el `super().save()` en una rama: ¿qué se rompe? | 🔴 |
| Métodos especiales (`__str__`) | `Persona.__str__` (nunca muestra la cédula) | `print(Persona.objects.first())` | 🔴 |
| Clases anidadas (`Meta`, `TextChoices`) | `Periodo.Tipo`, `Periodo.Meta` | `Periodo.Tipo.choices` | 🔴 |

## Nivel 4 · Django
| Concepto | Dónde verlo | Experimento | Estado |
|---|---|---|---|
| `settings.py`, `INSTALLED_APPS`, middleware | `config/settings.py` | Quita `nomina` de `INSTALLED_APPS` en una rama y levanta | 🔴 |
| Modelo → tabla, campo → columna | `models/*.py` | `\d nomina_cargo` en `psql` | 🔴 |
| Migraciones (estructura vs datos) | `nomina/migrations/` | `sqlmigrate nomina 0001`, `showmigrations` | 🔴 |
| Constraints (`UniqueConstraint`, `CheckConstraint`, `Q`, `F`) | `Contrato.Meta`, `Periodo.Meta` | Viola uno desde el shell y lee el error | 🔴 |
| ForeignKey, `on_delete=PROTECT`, `related_name` | `CuentaBancaria.persona` | `persona.cuentas.all()`; borra una persona con cuentas | 🔴 |
| ORM: `filter`, `exclude`, `.query` | `Persona.clean()` | `print(Cargo.objects.filter(activo=True).query)` | 🔴 |
| `clean()` vs `save()` vs constraint de BD | `Persona` | ¿Cuál se ejecuta con `objects.create()`? Pruébalo | 🔴 |
| Campo personalizado (`get_prep_value`, `from_db_value`) | `nomina/fields.py` | Guarda una cuenta y mírala en `psql` | 🔴 |
| Admin: `ModelAdmin`, inlines, `readonly_fields` | `nomina/admin.py` | Cambia `list_display` y recarga la página | 🔴 |
| Formularios: `ModelForm`, `clean_<campo>` | `admin.py` · `formulario_solo_escritura` | Deja la cuenta vacía al crear: ¿qué mensaje sale? | 🔴 |
| Tests: `TestCase` vs `SimpleTestCase`, `setUp`, `subTest` | `nomina/tests/` | Rompe un test a propósito y lee el reporte | 🔴 |
| Auditoría (`HistoricalRecords`) | `Persona.history` | `persona.history.all()` después de editar | 🔴 |

## Documentación oficial (referencia, no curso)
- Python, tutorial: https://docs.python.org/3/tutorial/
- Django, modelos: https://docs.djangoproject.com/en/5.2/topics/db/models/
- Django, constraints: https://docs.djangoproject.com/en/5.2/ref/models/constraints/
- Django, migraciones: https://docs.djangoproject.com/en/5.2/topics/migrations/
- Django, tests: https://docs.djangoproject.com/en/5.2/topics/testing/overview/
