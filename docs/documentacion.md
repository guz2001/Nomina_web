    # Documentación del proyecto — Sistema de Nómina

> Estado documentado: **Fase 2 en curso** (modelos para importar el histórico). Escrito el 2026-10-26.
> Este documento describe lo que **existe hoy en el código**. Lo que falta aparece marcado como *pendiente*.

---

## 1. Qué es y qué hace

Aplicación web para el área de Talento Humano que reemplazará el Excel histórico de nómina:

1. **Importar** el Excel histórico (pendiente: fase del importador).
2. **Gestionar liquidaciones mensuales o quincenales** por persona (pendiente: modelos de liquidación).
3. **Generar desprendibles** en PDF y XML (pendiente).
4. **Controlar permisos** granulares por rol, RBAC (pendiente).
5. **Auditar** quién cambió qué y cuándo (ya funciona en Persona, CuentaBancaria y Contrato).

Hay dos tipos de vinculación:

| | LABORAL | PRESTACION |
|---|---|---|
| Quién | Empleado con nómina | Contratista |
| Pago | SMMLV prorrateado por días + auxilio de transporte + extras/recargos + bonos | Honorarios fijos pactados |
| Descuentos y prestaciones | Salud 4 %, pensión 4 %, descuentos con motivo, prima | Ninguno |

### Lo que existe hoy y lo que no

| Capa | Estado |
|---|---|
| Entorno Docker/Podman (Postgres 16 + Django 5.2) | ✅ Funcionando |
| Catálogos: Cargo, Banco, Concepto | ✅ (Concepto: migración `0004`/`0005` **sin aplicar**) |
| Persona, CuentaBancaria (cifradas), Contrato | ✅ Aplicado en la BD |
| Periodo | ✅ Código y tests; migración `0004` **sin aplicar** |
| Admin de Django como primera interfaz | ✅ |
| ParametroLegal, Importacion, Liquidacion, LineaConcepto | ⏳ Pasos 6 a 8 de la fase 2 |
| Importador de Excel | ⏳ Fase siguiente |
| Cálculo de nómina (calculadoras por tipo de vinculación) | ⏳ No existe todavía |
| Vistas, URLs y templates propios | ⏳ No existen: `nomina/views.py` está vacío y `config/urls.py` solo enruta `/admin/` |
| RBAC, login propio, anti fuerza bruta (django-axes) | ⏳ Pendiente |
| Desprendibles PDF/XML (WeasyPrint) | ⏳ Pendiente |

---

## 2. Arquitectura

### 2.1 Vista general

```
 Navegador ──HTTP :8000──▶ ┌────────────────────────────────┐
                           │ contenedor web (Python 3.12)   │
                           │ Django 5.2  runserver          │
                           │  ├─ config/   (proyecto)       │
                           │  └─ nomina/   (app de negocio) │
                           └──────────────┬─────────────────┘
                                          │ red interna del compose (sin puerto al host)
                           ┌──────────────▼─────────────────┐
                           │ contenedor db (Postgres 16)    │
                           │ volumen pgdata                 │
                           └────────────────────────────────┘
```

### 2.2 Stack

| Pieza | Para qué | En uso hoy |
|---|---|---|
| Django 5.2.18 | Framework web, ORM, admin | Sí |
| PostgreSQL 16 | Base de datos | Sí |
| psycopg 3.3.6 | Driver Postgres | Sí |
| django-simple-history 3.13.0 | Auditoría (tablas históricas) | Sí |
| cryptography 50.0.2 | Cifrado Fernet y HMAC | Sí |
| Podman + docker-compose | Contenedores en Fedora | Sí |
| HTMX, Alpine.js | Interactividad en plantillas | Previsto, no instalado |
| WeasyPrint | PDF de desprendibles | Previsto, no instalado |
| django-axes | Anti fuerza bruta en login | Previsto, no instalado |

### 2.3 Principio de diseño: ACUERDO vs CUMPLIMIENTO

Es la idea que ordena todo el modelo de datos.

- **Acuerdo** (cambia con el tiempo): parámetros legales, historial de honorarios, reglas de bonificación. Se consulta para calcular mientras la liquidación está en **BORRADOR**.
- **Cumplimiento** (inmutable): la `Liquidacion` en estado **CERRADA** y sus `LineaConcepto`. Los PDF, XML, reportes y auditoría **leen solo de aquí** y nunca recalculan.

Por qué: si un desprendible de marzo se recalculara con el salario mínimo de hoy, mostraría un valor que nunca se pagó. Guardar la "foto" del pago evita esa discrepancia y hace la auditoría confiable.

### 2.4 Estructura de carpetas

```
Nomina_app/
├── .claude/settings.local.json     Permisos locales de Claude Code (no se versiona)
└── nomina-app/                     ← raíz del proyecto
    ├── CLAUDE.md                   Contexto y reglas de oro para el asistente
    ├── Dockerfile                  Imagen de la app web
    ├── docker-compose.yml          Servicios db + web
    ├── requirements.txt            Dependencias Python fijadas
    ├── manage.py                   Entrada de comandos Django
    ├── .env / .env.example         Variables de entorno (.env nunca se versiona)
    ├── .gitignore / .dockerignore  Qué no va a git ni a la imagen
    ├── .gitscript                  Script auxiliar de commit (ignorado por git)
    ├── .claude/                    Configuración de Claude Code del proyecto
    │   ├── settings.json           Modelo y reglas de denegación
    │   ├── skills/contexto-nomina  Reglas de negocio de la nómina
    │   ├── skills/explicame        Explicaciones tipo mentor + bitácora
    │   └── agents/                 arquitecto (revisor), verificador (tests)
    ├── config/                     Proyecto Django: settings, urls, wsgi, asgi
    ├── nomina/                     App de negocio
    │   ├── fields.py               Cifrado, huella y enmascarado
    │   ├── normalizacion.py        Normalización de textos y documentos
    │   ├── models/                 catalogos.py, personas.py, periodos.py
    │   ├── admin.py                Registro en el admin
    │   ├── migrations/             0001 a 0005
    │   ├── tests/                  70 tests
    │   └── views.py                Vacío (Django lo genera)
    └── docs/bitacora/              Bitácoras por fase
```

Por qué `config/` separado de `nomina/`: `config` es la "instalación" (configuración, URLs raíz); `nomina` es el negocio. Si mañana se agrega otra app (por ejemplo `reportes`), comparte la misma configuración.

---

## 3. Infraestructura, archivo por archivo

### 3.1 `docker-compose.yml`

| Bloque | Qué hace | Por qué |
|---|---|---|
| `db.image: docker.io/library/postgres:16` | Postgres 16 | Nombre completo porque Podman no adivina el registro |
| `db.env_file: .env` | Toma `POSTGRES_DB/USER/PASSWORD` del `.env` | Una sola fuente de verdad para las credenciales |
| `db.volumes: pgdata` | Guarda los datos en un volumen | Los datos sobreviven a `down`/`up` |
| *(sin `ports`)* | Postgres no se publica al host | Solo `web` puede alcanzarlo; menos superficie de ataque |
| `db.healthcheck` (`pg_isready`) | Marca la BD como sana cuando acepta conexiones | Lo usa `depends_on` de `web` |
| `web.build: .` | Construye con el `Dockerfile` | |
| `web.ports: 8000:8000` | Publica la app en `localhost:8000` | |
| `web.volumes: .:/app:Z` | Monta el código en el contenedor | El `runserver` recarga al editar; `:Z` por SELinux en Fedora |
| `web.userns_mode: keep-id` | El UID 1000 del host coincide con `app` dentro | En Podman rootless, sin esto el usuario no root no podría escribir en el montaje |
| `web.depends_on: db: service_healthy` | `web` espera a que Postgres esté sano | Evita errores de conexión al arrancar |
| `web.healthcheck` (urllib a `:8000`) | Comprueba que Django responde | La imagen slim no trae `curl` |

### 3.2 `Dockerfile`

| Línea | Qué hace |
|---|---|
| `FROM python:3.12-slim` | Imagen base pequeña |
| `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1` | Sin `.pyc` y logs sin buffer (se ven al instante) |
| `RUN useradd --uid 1000 --create-home app` | Usuario no root con el mismo UID que el del host |
| `WORKDIR /app` | Carpeta de trabajo |
| `COPY requirements.txt` + `pip install` | Se copian y se instalan las dependencias **antes** que el código, para que Docker reutilice esa capa cuando solo cambia el código |
| `COPY --chown=app:app . .` | Copia el código con el dueño correcto |
| `USER app` | Todo corre sin privilegios de root |
| `CMD runserver 0.0.0.0:8000` | Servidor de desarrollo. **No es para producción** |

### 3.3 `requirements.txt`

Cuatro dependencias con versión exacta (`==`): `Django`, `psycopg[binary]`, `django-simple-history`, `cryptography`. Se fijan para que el entorno sea reproducible y una actualización no cambie el comportamiento sin que se note.

### 3.4 `.env.example` (el `.env` real nunca se lee ni se versiona)

| Variable | Uso |
|---|---|
| `DJANGO_SECRET_KEY` | Firma de sesiones y tokens. Obligatoria |
| `DJANGO_DEBUG` | `True` solo en desarrollo |
| `DJANGO_ALLOWED_HOSTS` | Lista separada por comas |
| `POSTGRES_DB/USER/PASSWORD/HOST/PORT` | Conexión a la BD |
| `FERNET_KEYS` | Claves de cifrado (la primera cifra, todas descifran). Obligatoria |
| `DOCUMENTO_HMAC_KEY` | Clave de la huella de cédula. Obligatoria |

> ⚠️ Si se pierde `FERNET_KEYS`, las cuentas y cédulas cifradas **no se pueden recuperar**. Respaldarla fuera del repositorio.

### 3.5 `.gitignore` y `.dockerignore`

Ambos bloquean datos sensibles: `.env*`, `datos_privados/`, `*.xlsx`, `*.xls`, `*.csv`. Lo hacen en dos lugares porque son dos fronteras distintas: `.gitignore` evita subir secretos al repositorio y `.dockerignore` evita que queden **dentro de la imagen**. `.gitignore` permite excepcionalmente `fixtures/**/*.xlsx` (datos anonimizados) y `.env.example`.

### 3.6 `config/settings.py`

Solo se documentan las líneas propias; el resto es el esqueleto que genera Django.

| Líneas | Qué hace | Por qué |
|---|---|---|
| 23 | `SECRET_KEY = os.environ['DJANGO_SECRET_KEY']` | Sin valor por defecto: si falta, el arranque falla en vez de usar una clave insegura |
| 25 | `DEBUG` por defecto `False` | El modo seguro es el predeterminado |
| 27 | `ALLOWED_HOSTS` desde el entorno | |
| 31 | `FERNET_KEYS` como lista | Permite rotar claves (ver 4.2) |
| 33 | `DOCUMENTO_HMAC_KEY` | Sin valor por defecto, igual que la anterior |
| 45 | `'simple_history'` en `INSTALLED_APPS` | Activa la auditoría |
| 46 | `'nomina'` | Registra la app de negocio |
| 57-58 | `HistoryRequestMiddleware` | Le dice a simple-history qué usuario hace la petición, para anotar al autor del cambio |
| 84-93 | `DATABASES` con Postgres | Todo viene del entorno; `HOST` por defecto `db` (nombre del servicio) |
| 118 | `LANGUAGE_CODE = 'es-co'` | Interfaz en español de Colombia |
| 120 | `TIME_ZONE = 'America/Bogota'` | Fechas en hora local |
| 124 | `USE_TZ = True` | Guarda en UTC, muestra en hora local |
| 135 | `DEFAULT_AUTO_FIELD = BigAutoField` | IDs de 64 bits |

### 3.7 `config/urls.py`, `wsgi.py`, `asgi.py`, `manage.py`, `nomina/apps.py`

Archivos estándar de Django:

- `urls.py`: solo `path('admin/', admin.site.urls)`. **No hay URLs propias todavía.**
- `wsgi.py` / `asgi.py`: puntos de entrada para servidores de producción (hoy no se usan, porque corre `runserver`).
- `manage.py`: ejecuta comandos (`migrate`, `test`, `makemigrations`).
- `apps.py`: declara la app `nomina` con IDs `BigAutoField`.

---

## 4. La app `nomina`, archivo por archivo

### 4.1 `nomina/normalizacion.py` (26 líneas)

Funciones puras, sin base de datos. El importador las reutilizará.

**`normalizar_texto(valor)`** (líneas 5-12)

| Línea | Qué hace |
|---|---|
| 10 | `unicodedata.normalize('NFKD', valor or '')`: separa cada letra de su tilde (`é` → `e` + acento). El `or ''` evita fallar con `None` |
| 11 | Descarta los caracteres de acento (`combining`) |
| 12 | `re.sub(r'\s+', ' ', ...)` colapsa espacios dobles, `.strip()` quita los de los bordes, `.upper()` pasa a mayúsculas |

Por qué: el Excel trae "Auxiliar", "auxiliar " y "Auxiliár" para el mismo cargo. Comparar por esta clave normalizada evita duplicados.

**`normalizar_documento(valor)`** (líneas 15-26)

| Línea | Qué hace |
|---|---|
| 22-23 | Si llega `float`, lanza `ValueError`: un float pierde dígitos en números largos y deja `"1234567.0"`, que daría otra huella y permitiría duplicados |
| 24-25 | `None` devuelve `''` |
| 26 | Quita espacios, puntos y guiones, convierte con `str()` (acepta `int`) y pasa a mayúsculas (pasaportes con letras) |

### 4.2 `nomina/fields.py` (57 líneas)

El corazón de la seguridad de datos.

| Líneas | Pieza | Qué hace y por qué |
|---|---|---|
| 11-13 | `_fernet()` | Arma un `MultiFernet` con todas las claves de `FERNET_KEYS`. **Cifra con la primera, descifra con cualquiera.** Para rotar: poner la clave nueva primero y dejar la vieja detrás. Se arma en cada llamada para que los tests puedan cambiar la clave |
| 16-24 | `huella_hmac(valor)` | HMAC-SHA256 con `DOCUMENTO_HMAC_KEY`. Da el mismo resultado siempre para la misma entrada (determinista) |
| 27-29 | `huella_documento(numero)` | `huella_hmac(normalizar_documento(numero))`. **Es la única puerta** para huellar cédulas: `Persona.save()` y el admin usan solo esta, de modo que nadie normaliza distinto en otro sitio |
| 32-37 | `enmascarar(texto)` | `'9876543210'` → `'****3210'`. Con 4 caracteres o menos muestra solo `****`, para no exponer cuentas cortas |
| 40-57 | `CampoCifrado(TextField)` | Campo que **cifra al guardar** (`get_prep_value`, líneas 47-51) y **descifra al leer** (`from_db_value`, líneas 53-57) |

Detalles del `CampoCifrado`:

- `None` y `''` pasan sin cifrar (línea 49 y 55): un vacío no merece un token largo.
- Si la clave no sirve, `decrypt` lanza `InvalidToken` (línea 56-57): **falla en voz alta** en vez de mostrar basura.
- Python ve texto plano; la BD guarda `gAAAA…`. No hay `to_python`, así que formularios y `loaddata` entregan texto plano que se cifra al guardar.
- **Limitación:** no se puede filtrar por este campo (`filter(numero='123')` nunca coincide), porque Fernet produce un texto distinto en cada cifrado.

**¿Por qué una huella HMAC aparte?** Porque pedimos dos cosas que chocan: la cédula debe ir cifrada (regla de oro 4) **y** ser única. Como no se puede aplicar `UNIQUE` a un valor que cambia en cada cifrado, se guarda además una huella estable (`documento_hash`) y la unicidad se pone sobre `(tipo_documento, documento_hash)`. Se usa HMAC con clave y no un SHA-256 simple porque las cédulas son un espacio de búsqueda pequeño: sin la clave, alguien con acceso a la BD podría probar todos los números y recuperarlas.

### 4.3 `nomina/models/catalogos.py`

**`CatalogoNormalizado`** (clase abstracta, no crea tabla)

- Campos: `nombre` y `nombre_normalizado` (`unique=True`, `editable=False`).
- `save()`: colapsa los espacios del nombre y calcula `nombre_normalizado` con `normalizar_texto`.
- `__str__`: devuelve el nombre.
- Por qué: **"Auxiliar", "auxiliar " y "Auxiliár" chocan con `IntegrityError`**, y lo garantiza la base de datos aunque falle el código.

**`Cargo(CatalogoNormalizado)`**: añade `activo` (por defecto `True`). Un cargo en desuso se desactiva, no se borra.

**`Banco(CatalogoNormalizado)`**: sin campos extra.

**`Concepto`**: tipo de línea de una liquidación.

- `codigo` (único, hasta 30 caracteres), `nombre`, `naturaleza` (`DEVENGO` o `DEDUCCION`).
- Ordenado por código.
- Por qué es una tabla y no columnas: **cada concepto de pago o descuento es una fila**, nunca una columna nueva. Agregar un concepto no requiere cambiar el esquema.
- El `codigo` lo referencia el código de cálculo y el importador, por eso el admin lo deja de solo lectura una vez creado.

### 4.4 `nomina/models/periodos.py`

**`Periodo`**

| Campo | Detalle |
|---|---|
| `anio`, `mes` | Enteros pequeños positivos |
| `tipo` | `MENSUAL` (por defecto), `Q1`, `Q2`: los requerimientos piden nómina mensual o quincenal |
| `estado` | `ABIERTO` (por defecto) o `CERRADO` |

Restricciones en la BD:

- `periodo_unico`: único por `(anio, mes, tipo)`. El mismo mes admite MENSUAL, Q1 y Q2, pero no dos Q1 iguales.
- `periodo_mes_valido`: `mes` entre 1 y 12, con mensaje claro para el admin.

`__str__`: `2025-03` para mensuales y `2025-11 Q2` para quincenas. Orden: más reciente primero.

### 4.5 `nomina/models/personas.py` (150 líneas)

**`Persona`** (líneas 13-64)

| Líneas | Qué hace | Por qué |
|---|---|---|
| 14-21 | `TipoDocumento` (CC, CE, TI, PA, PEP, PPT, NIT) | Los documentos que aparecen en la nómina colombiana |
| 23-27 | `tipo_documento`, `numero_documento` (cifrado), `documento_hash`, `nombre_completo` | `documento_hash` es `editable=False`: lo calcula el sistema, nadie lo escribe |
| 29 | `history = HistoricalRecords()` | Crea la tabla `HistoricalPersona` y anota cada alta, cambio o baja con su autor |
| 33-37 | `UniqueConstraint(tipo_documento, documento_hash)` | Dos personas no pueden compartir documento, aunque se escriba con puntos o espacios |
| 39-41 | `__str__` devuelve solo el nombre | **Nunca el documento**: los `__str__` terminan en logs y mensajes de error |
| 43-44 | `documento_enmascarado()` | Para mostrar `****4567` |
| 46-56 | `clean()` | Valida para formularios: rechaza documento vacío y detecta duplicados con un mensaje legible, para que el admin no muestre un error 500 |
| 58-64 | `save()` | Normaliza el número, rechaza el vacío con `ValidationError`, calcula la huella con `huella_documento` y guarda |

**`CuentaBancaria`** (líneas 67-89)

- `persona` y `banco` con `on_delete=PROTECT`: no se puede borrar una persona ni un banco que tenga cuentas.
- `tipo`: `AHORROS`, `CORRIENTE` o `DESCONOCIDO` (por defecto): el Excel histórico no siempre lo indica.
- `numero` es `CampoCifrado` y **texto**, no número: el Excel mezcla `int` y `str`, y hay ceros a la izquierda que un entero perdería.
- `activa`: una cuenta en desuso se desactiva.
- `history`: auditoría, y el histórico también queda cifrado porque copia la misma clase de campo.
- `numero_enmascarado()` → `****3210`.

**`Contrato`** (líneas 92-150)

- `persona` y `cargo` con `PROTECT`.
- `tipo_vinculacion`: `LABORAL` o `PRESTACION`.
- `fecha_ingreso`; `fecha_retiro` y `observacion_retiro` opcionales. Un contrato **sin fecha de retiro está vigente**.
- No incluye `valor_honorarios`: eso pertenece al historial de honorarios (acuerdo), fuera de esta fase.

Reglas de negocio confirmadas para contratos:

| Regla | Dónde se hace cumplir | Líneas |
|---|---|---|
| El retiro no puede ser anterior al ingreso | `CheckConstraint` en la BD | 109-114 |
| Una persona tiene **un solo contrato vigente** a la vez | `UniqueConstraint` parcial (solo filas con `fecha_retiro IS NULL`), en la BD | 116-124 |
| Los contratos de una persona **no se solapan** | `clean()` en Python | 130-150 |

Cómo decide `clean()` si hay solape (fechas **inclusivas**, sin retiro = abierto): hay solape si el otro contrato termina en o después de mi ingreso **y** empieza en o antes de mi retiro. Un contrato es **consecutivo** (válido) cuando su ingreso es estrictamente posterior al retiro del anterior. Si el contrato nuevo es vigente, `clean()` omite comparar contra otros vigentes (líneas 137-140), porque ya lo rechaza la restricción única, y así se evita mostrar dos mensajes por lo mismo.

> ⚠️ **Límite conocido:** `clean()` solo corre con `full_clean()` (lo hace el admin). `Contrato.objects.create()` y `save()` no lo ejecutan. El único caso garantizado por la BD es el de dos vigentes. El **importador deberá llamar `full_clean()`**; si se quiere garantía total, Postgres permite una `ExclusionConstraint` sobre rangos de fechas (requiere la extensión `btree_gist`).

### 4.6 `nomina/models/__init__.py`

Re-exporta todos los modelos para poder escribir `from nomina.models import Persona`. Django descubre los modelos por este paquete.

### 4.7 `nomina/admin.py` (144 líneas)

El admin de Django es la **primera interfaz web** del sistema.

**`formulario_solo_escritura(modelo, campo, etiqueta, widget)`** (líneas 10-37). Fábrica de formularios para campos cifrados:

| Líneas | Qué hace |
|---|---|
| 22 | `exclude = (campo,)`: el campo real nunca entra al formulario, así que su valor **nunca se escribe en el HTML** |
| 18 | Agrega `numero_nuevo`, un campo opcional para escribir el valor |
| 24-28 | `clean_numero_nuevo`: obligatorio al **crear**, opcional al **editar** (vacío = conservar el actual) |
| 30-35 | `clean`: si hay valor nuevo, lo asigna a la instancia **antes** de que se ejecute la validación del modelo, para que `Persona.clean()` lo vea |

Por qué "solo escritura": mostrar el número completo al editar lo dejaría en el HTML, en el historial del navegador y en capturas de pantalla.

**Registros**

| Admin | Qué ofrece |
|---|---|
| `CargoAdmin`, `BancoAdmin` | Lista, búsqueda, `nombre_normalizado` solo lectura (y filtro `activo` en Cargo) |
| `CuentaBancariaInline` | Dentro de Persona, **solo lectura** y sin agregar: las cuentas se crean desde su propio formulario, donde actúa el campo de solo escritura |
| `ContratoInline` | Dentro de Persona, editable |
| `PersonaAdmin` | Historial (`SimpleHistoryAdmin`), documento enmascarado, campo `numero_nuevo` de texto. **Búsqueda por cédula** (líneas 93-98): además del nombre, calcula `huella_documento(término)` y busca por `documento_hash`; por eso `80.123.456` y `80123456` encuentran a la misma persona |
| `CuentaBancariaAdmin` | Historial, número enmascarado, `numero_nuevo` como campo de contraseña (`render_value=False`), `list_select_related` para evitar consultas repetidas (N+1) |
| `ContratoAdmin` | Historial, filtros por tipo y cargo, jerarquía por fecha de ingreso |
| `ConceptoAdmin` | `codigo` de solo lectura al editar (líneas 136-138) |
| `PeriodoAdmin` | Filtros por estado, tipo y año |

> No agregar `'list_changes'` a `history_list_display`: mostraría el número completo en la pantalla de historial.

### 4.8 `nomina/views.py`

Archivo vacío que genera Django. Aún no hay vistas propias.

---

## 5. Migraciones

| Migración | Estado | Qué hace |
|---|---|---|
| `0001_initial` | Aplicada | Crea `Banco` y `Cargo` |
| `0002_historicalpersona_persona_...` | Aplicada | Crea `Persona`, `CuentaBancaria` y sus dos tablas históricas |
| `0003_historicalcontrato_contrato` | Aplicada | Crea `Contrato` e `HistoricalContrato`, con el `CheckConstraint` y el índice único parcial |
| `0004_concepto_periodo` | **Pendiente de aplicar** | Crea `Concepto` y `Periodo` con sus restricciones |
| `0005_sembrar_conceptos` | **Pendiente de aplicar** | Migración de datos: siembra 15 conceptos |

**Conceptos sembrados en `0005`** (get_or_create, reversible):

- **Devengos (12):** `SALARIO`, `AUX_TRANSPORTE`, `HED`, `HEN`, `HDF`, `HEDDF`, `HENDF`, `RN`, `RNDF`, `BONIFICACION`, `HONORARIOS`, `PRIMA`.
- **Deducciones (3):** `SALUD`, `PENSION`, `DESCUENTO`.

Decisiones de la migración de datos:

- `get_or_create`: si alguien ya creó un código a mano, no se pisa.
- Las naturalezas van como texto literal y no como los `choices` del modelo, porque una migración no debe depender del código actual.
- La reversa borra solo esos 15 códigos. Cuando existan líneas de liquidación con `PROTECT`, deshacerla fallará, y es lo correcto.
- Son catálogos, **no valores legales**. Los valores legales (SMMLV, factores) irán en `ParametroLegal` y no se siembran, para no inventar cifras.
- Los nombres son etiquetas de pantalla y no afectan los cálculos; se corrigen en el admin sin migración.

Las tablas históricas de simple-history usan `db_constraint=False` y `DO_NOTHING` en sus llaves foráneas, para que el historial sobreviva aunque el registro original desaparezca.

---

## 6. Modelo de datos

### 6.1 Lo que existe

```mermaid
erDiagram
    PERSONA ||--o{ CUENTA_BANCARIA : "tiene"
    PERSONA ||--o{ CONTRATO : "tiene"
    BANCO ||--o{ CUENTA_BANCARIA : "emite"
    CARGO ||--o{ CONTRATO : "define"

    PERSONA {
        string tipo_documento
        text numero_documento "cifrado Fernet"
        string documento_hash "HMAC, unico con tipo"
        string nombre_completo
    }
    CUENTA_BANCARIA {
        string tipo "AHORROS CORRIENTE DESCONOCIDO"
        text numero "cifrado Fernet"
        bool activa
    }
    CONTRATO {
        string tipo_vinculacion "LABORAL PRESTACION"
        date fecha_ingreso
        date fecha_retiro "NULL = vigente"
        text observacion_retiro
    }
    CARGO {
        string nombre
        string nombre_normalizado "unico"
        bool activo
    }
    BANCO {
        string nombre
        string nombre_normalizado "unico"
    }
    PERIODO {
        int anio
        int mes
        string tipo "MENSUAL Q1 Q2"
        string estado "ABIERTO CERRADO"
    }
    CONCEPTO {
        string codigo "unico"
        string nombre
        string naturaleza "DEVENGO DEDUCCION"
    }
```

Persona, CuentaBancaria y Contrato tienen además una tabla `Historical…` con el historial de cambios. `PERIODO` y `CONCEPTO` aún no se relacionan con nada: lo harán con `Liquidacion` y `LineaConcepto`.

### 6.2 Lo que viene (fase 2, pasos 6 a 8)

```mermaid
erDiagram
    CONTRATO ||--o{ LIQUIDACION : "genera"
    PERIODO ||--o{ LIQUIDACION : "agrupa"
    CARGO ||--o{ LIQUIDACION : "congela cargo"
    CUENTA_BANCARIA |o--o{ LIQUIDACION : "congela cuenta de pago"
    IMPORTACION |o--o{ LIQUIDACION : "origen"
    LIQUIDACION ||--o{ LINEA_CONCEPTO : "contiene"
    CONCEPTO ||--o{ LINEA_CONCEPTO : "tipifica"

    LIQUIDACION {
        int dias_trabajados
        decimal total_devengado
        decimal total_deducciones
        decimal neto_pagado
        string estado "BORRADOR CERRADA"
        string hoja_origen
        int fila_origen
    }
    LINEA_CONCEPTO {
        decimal cantidad
        decimal factor "nullable"
        decimal valor
        string detalle "motivo"
    }
    IMPORTACION {
        string nombre_archivo
        string hash_sha256
        string estado
        json resumen
    }
    PARAMETRO_LEGAL {
        string clave
        decimal valor
        date vigente_desde "unico con clave"
    }
```

Decisiones ya aprobadas para estos modelos:

- **`Liquidacion` congela el cumplimiento**: guarda su propio `cargo` y su `cuenta_bancaria` (la cuenta a la que se pagó). Desprendibles y auditoría leen de aquí y no de `Contrato` ni de `Persona`, que pueden cambiar después.
- **`LineaConcepto.detalle`** guarda el motivo de descuentos y bonificaciones.
- **Inmutabilidad**: una `Liquidacion` CERRADA no se puede editar ni borrar. Se protege en `save()`, `delete()`, `QuerySet.update()` y `QuerySet.delete()`, y las líneas heredan la protección de su liquidación. Pasar de BORRADOR a CERRADA sí se permite, y también crear una ya CERRADA, porque así entrará el histórico.
- **Límite conocido**: SQL crudo y `bulk_create` en líneas se saltan esa protección. Una garantía a nivel de BD requeriría un trigger de Postgres.
- `ParametroLegal` es único por `(clave, vigente_desde)`; `vigente(clave, fecha)` devolverá el valor más reciente con `vigente_desde <= fecha`.

---

## 7. Reglas de negocio de la nómina

Las reglas están en el skill `.claude/skills/contexto-nomina/SKILL.md`. **Hoy no existe código de cálculo**: la tabla indica qué se implementará.

| Regla | Detalle |
|---|---|
| Salario LABORAL | SMMLV vigente (de `ParametroLegal`) prorrateado por días |
| Auxilio de transporte | Se paga a los LABORAL |
| Salud y pensión | 4 % y 4 %, descontados |
| Bonificación | Por cargo, prorrateada por días |
| Descuentos | Con motivo obligatorio |
| PRESTACION | Honorarios del contrato; sin extras, prestaciones ni descuentos de nómina; soporte de seguridad social adjunto |
| Jornada máxima | 42 horas semanales |

**Factores de recargo** (parámetros con vigencia, porque el dominical sube por ley):

| Factor | Concepto |
|---|---|
| 1.00 | Ordinaria diurna |
| 1.25 | Extra diurna (`HED`) |
| 1.35 | Ordinaria nocturna (`RN`) |
| 1.75 | Extra nocturna (`HEN`) |
| 1.90 | Ordinaria dominical/festiva (`HDF`) |
| 2.15 | Extra diurna dominical/festiva (`HEDDF`) |
| 2.25 | Nocturna dominical/festiva (`RNDF`) |
| 2.65 | Extra nocturna dominical/festiva (`HENDF`) |

La correspondencia entre factores y códigos es la lectura que se hizo del skill; conviene confirmarla con el contador.

**Diseño previsto:** una calculadora por tipo de vinculación (patrón Strategy).

### Pendientes de validar con el contador (no implementar como verdad)

1. El Excel calcula el valor hora como `(salario + auxilio) / 30 / 8.744`. Lo usual con 42 horas es `salario / 210`, sin auxilio.
2. Las bonificaciones por cargo, ¿son salariales o no? Aplica la regla del 40 % (Ley 1393 de 2010).
3. Supervisor: la bonificación sería la diferencia para completar un monto fijo superior al mínimo.

### Calidad de datos del Excel (para el importador)

- El encabezado cambia de fila (2 en las hojas de 2025, 1 en 2026) y las columnas van de 21 a 29: **mapear por nombre de columna normalizado, nunca por posición**.
- Cargos con variantes y valores no listados (Polivalente, Auxiliar, Inspector, Conductor); "Inactivo" es un estado, no un cargo.
- Bancos con espacios al final; el número de cuenta mezcla `int` y `str`: guardar como texto.
- **Las cédulas llegan como `int`: nunca dejar que pasen por `float`.**
- Fórmulas en celdas de entrada (por ejemplo `=30-26`), notas sueltas y `#REF!`: marcar la fila como "requiere revisión".
- Leer con `openpyxl` dos veces: `data_only=True` (valores cacheados, que sirven de oráculo para los tests del motor de cálculo) y `data_only=False` (detectar fórmulas).
- Ignorar las hojas que no son nómina mensual. El periodo lo confirma el usuario al importar.

---

## 8. Seguridad

| Medida | Cómo funciona | Dónde |
|---|---|---|
| Cifrado de cédulas y cuentas | Fernet (AES-128-CBC + HMAC) en el campo `CampoCifrado` | `nomina/fields.py` |
| Rotación de claves | `MultiFernet`: cifra con la primera clave, descifra con cualquiera | `_fernet()` |
| Unicidad y búsqueda de cédulas sin descifrar | Huella HMAC-SHA256 con clave aparte | `huella_documento` |
| Enmascarado | `****1234` en listas, formularios e historial | `enmascarar`, admin |
| Campos de solo escritura en el admin | El número real nunca va en el HTML | `formulario_solo_escritura` |
| `__str__` sin datos sensibles | Evita fugas en logs y errores | `Persona.__str__` |
| Secretos fuera del código | Todo viene del entorno, sin valores por defecto | `settings.py` |
| Datos reales vetados | `.gitignore`, `.dockerignore` y reglas de denegación de Claude Code | ver 3.5 y 10 |
| Contenedor sin root | `USER app` | `Dockerfile` |
| Postgres no expuesto | Sin `ports:` | `docker-compose.yml` |
| `PROTECT` en llaves foráneas | No se borran personas, bancos ni cargos en uso | modelos |
| Auditoría con autor | simple-history + middleware | `settings.py` |

**Reglas de oro** (de `CLAUDE.md`, no negociables):

1. Nunca leer, copiar ni mostrar datos reales (Excel reales, `.env`, `datos_privados/`). Se desarrolla con fixtures anonimizados.
2. Una liquidación CERRADA es inmutable. Las correcciones son ajustes en otro periodo.
3. Los valores legales viven en `ParametroLegal` con vigencia, nunca como constantes en el código.
4. Cuentas y cédulas: texto cifrado, nunca en logs.
5. Dinero siempre en `DecimalField`, jamás `float`.
6. Pasos pequeños: un cambio, un test, una explicación.
7. `dumpdata` exporta en claro. Los respaldos se hacen solo con `pg_dump`; nunca `dumpdata` ni fixtures con datos reales.
8. Los usuarios nunca se borran, se desactivan (`is_active=False`).

---

## 9. Pruebas (70 tests)

Se ejecutan con `podman compose exec web python manage.py test` sobre una BD de prueba descartable (`test_nomina`).

| Archivo | Tests | Qué comprueba |
|---|---|---|
| `test_catalogos.py` | 6 | Normalización de texto; "Auxiliar", "auxiliar " y "Auxiliár" chocan en Cargo y Banco |
| `test_cifrado.py` | 11 | Ida y vuelta del cifrado; dos cifrados del mismo valor son distintos y empiezan por `gAAAA`; `None` y `''` sin cifrar; rotación de claves; huella determinista; `int` aceptado y `float` rechazado; `1.234.567`, `1234567` y ` 1234567 ` dan la misma huella |
| `test_personas.py` | 24 | Persona: documento normalizado, duplicados con otro formato, mismo número con otro tipo, documento vacío, `__str__` sin documento, historial. CuentaBancaria: ceros a la izquierda, enmascarado, `PROTECT`. **Lectura cruda de la BD** que demuestra que `numero_documento` y `numero` son ilegibles, incluso en las tablas históricas. Admin: ninguna de 7 páginas expone el número completo, búsqueda por cédula en varios formatos, reemplazo y conservación del número, error claro (no 500) con documento repetido |
| `test_contratos.py` | 19 | Retiro posterior al ingreso, un solo vigente (error en BD y un solo mensaje en `full_clean`), seis formas de solape, contratos consecutivos válidos, `PROTECT`, historial |
| `test_periodos_conceptos.py` | 10 | Los 15 conceptos sembrados con su naturaleza, unicidad de código y de periodo, mes entre 1 y 12, orden y `__str__` |

Dos hallazgos que los tests dejan documentados: la protección contra solapes depende de `full_clean()`, y la lectura cruda confirma que el cifrado funciona en la base de datos y no solo en Python.

---

## 10. Cómo se trabaja (configuración de Claude Code)

| Archivo | Para qué |
|---|---|
| `CLAUDE.md` | Contexto del proyecto, comandos y reglas de oro. Se carga en cada sesión |
| `.claude/settings.json` | Modelo `opusplan`; **deniega** leer o editar `datos_privados/`, leer `.env` y `.env.*`, y ejecutar `git push` |
| `.claude/skills/contexto-nomina` | Reglas de negocio de la nómina (se carga cuando hace falta) |
| `.claude/skills/explicame` | Explica los cambios recientes en formato mentor y los guarda en `docs/bitacora/` |
| `.claude/agents/arquitecto` | Revisor de solo lectura: datos sensibles, acuerdo vs cumplimiento, RBAC, reglas de negocio, escalabilidad |
| `.claude/agents/verificador` | Ejecuta `makemigrations --check` y los tests, y devuelve un resumen corto |
| `docs/bitacora/` | Registro por fase de lo que se hizo y por qué |

Flujo por fase: `plan → implementar → /explicame → @arquitecto revisa → corregir → commit → /clear`.

### Comandos habituales

```bash
podman compose up -d                                   # levantar
podman compose ps                                      # estado
podman inspect -f '{{.State.Health.Status}}' nomina-app-web-1   # salud
podman compose exec web python manage.py test          # tests
podman compose exec web python manage.py makemigrations nomina
podman compose exec web python manage.py migrate
podman compose exec web python manage.py createsuperuser   # primer usuario del admin
```

Primer uso: `cp .env.example .env` y rellenar `DJANGO_SECRET_KEY`, la contraseña de Postgres, `FERNET_KEYS` y `DOCUMENTO_HMAC_KEY`.

---

## 11. Flujos de ejemplo (todo ocurre en el admin, `http://localhost:8000/admin/`)

**Alta de una persona**

1. El usuario entra a *Personas → Añadir* (`PersonaAdmin`).
2. Escribe tipo de documento, número (en el campo `numero_nuevo`) y nombre.
3. `formulario_solo_escritura.clean` asigna el número a la instancia; `Persona.clean()` normaliza el número y consulta si ya existe uno con la misma huella.
4. Al guardar, `Persona.save()` normaliza, calcula `documento_hash` y guarda. `CampoCifrado.get_prep_value` cifra el número antes de que llegue a Postgres.
5. simple-history inserta una fila en `HistoricalPersona` con el usuario que hizo el cambio.
6. La lista muestra `****4567`.

**Búsqueda por cédula**

1. El usuario escribe `80.123.456` en el buscador.
2. `PersonaAdmin.get_search_results` busca por nombre y, además, calcula `huella_documento("80.123.456")`, que es la misma que la de `80123456`.
3. Filtra por `documento_hash`. Nunca descifra nada.

**Retiro de un contrato**

1. En *Contratos* (o en el inline de la persona) se pone la `fecha_retiro` y la `observacion_retiro`.
2. `Contrato.clean()` y las restricciones de la BD validan las fechas.
3. Queda auditado en `HistoricalContrato`, y la persona queda libre para un contrato nuevo.

---

## 12. Decisiones de diseño y por qué

| Decisión | Por qué | Alternativa descartada |
|---|---|---|
| Podman + `docker-compose` oficial con `podman.socket` | Soporte fiable de `depends_on: service_healthy` | `podman-compose` |
| `userns_mode: keep-id` y `:Z` | Permisos del montaje en Podman rootless con SELinux | Correr como root |
| Postgres sin puerto publicado | Reduce la superficie de ataque | Publicar 5432 |
| Todo en variables de entorno, sin valores por defecto para secretos | Falla al arrancar en vez de funcionar inseguro | Valores por defecto en `settings.py` |
| `psycopg 3.3.6` | Última estable compatible con Django 5.2 | psycopg2 |
| Dependencias con `==` | Entorno reproducible | Rangos de versión |
| Normalización con `unique` en la BD | La BD garantiza la unicidad aunque falle el código | Validar solo en Python |
| Cédula cifrada **y** huella HMAC | Cumple "cifrada" y "única" a la vez, y permite buscar | Cédula en claro (incumple la regla 4) |
| HMAC con clave, no SHA-256 simple | Un espacio de cédulas pequeño se podría adivinar por fuerza bruta | Hash simple |
| `CampoCifrado` propio (~20 líneas) | Sin dependencias abandonadas | `django-fernet-fields` |
| `MultiFernet` con lista de claves | Rotación de claves sin migrar datos de golpe | Una sola clave |
| Campos cifrados "solo escritura" en el admin | El número completo nunca viaja al navegador | Mostrarlo al editar |
| Números de cuenta como texto | Ceros a la izquierda y mezcla `int`/`str` en el Excel | Enteros |
| `PROTECT` en las llaves foráneas | No se pierde información que ya se usó | `CASCADE` |
| Unicidad parcial para el contrato vigente | La BD garantiza un solo vigente por persona | Solo validar en Python |
| Solape de fechas en `clean()` | Es más simple que una `ExclusionConstraint`, pero con límite documentado | Restricción de exclusión (requiere `btree_gist`) |
| `Periodo.tipo` (MENSUAL/Q1/Q2) | Los requerimientos piden nómina mensual o quincenal | Solo mensual |
| Conceptos como filas | Agregar un concepto no cambia el esquema | Una columna por concepto, como el Excel |
| Catálogos y parámetros legales fuera del código | Cambian con la ley; las migraciones no inventan cifras | Constantes en el código |
| Modelos en un paquete (`models/`) y tests en un paquete (`tests/`) | Un archivo por tema; escala mejor | Un solo `models.py` y `tests.py` |
| Migraciones pequeñas y revisables, una por grupo de modelos | Se pueden leer y deshacer | Una migración gigante |
| Usuarios no se borran | Evita auditoría sin autor | Permitir el borrado |

---

## 13. Pendientes y riesgos

### Pendiente en la fase 2
1. Aplicar `0004` y `0005`, tras la revisión.
2. **Paso 6:** `ParametroLegal`.
3. **Paso 7:** `Importacion`.
4. **Paso 8:** `Liquidacion`, `LineaConcepto` e inmutabilidad.
5. **Paso 9:** cerrar la bitácora de la fase.
6. `/explicame` y revisión de `@arquitecto`, y luego commit.

### Pendiente en fases posteriores
- Importador de Excel (debe llamar `full_clean()`, convertir cédulas a `int`, mapear columnas por nombre y marcar filas dudosas).
- Calculadoras por tipo de vinculación y validación con el contador.
- RBAC, login propio, django-axes, y el `UserAdmin` sin borrado y con acción "desactivar" (regla 8).
- Desprendibles PDF/XML con WeasyPrint.
- Vistas con plantillas, HTMX y Alpine.js.

### Riesgos
| Riesgo | Detalle y mitigación |
|---|---|
| **Pérdida de claves** | Sin `FERNET_KEYS` no se recuperan cuentas ni cédulas. Respaldarlas fuera del repositorio |
| **Cambio de `DOCUMENTO_HMAC_KEY`** | Invalida todas las huellas: habría que recalcularlas. No tiene mecanismo de rotación |
| **Validaciones que dependen de `full_clean()`** | Solape de contratos y duplicados de documento en Python. Quien guarde por `create()` o `save()` sin llamarlo se salta las reglas no respaldadas por la BD |
| **Inmutabilidad a nivel de aplicación** | SQL crudo y `bulk_create` la evitan; un trigger de Postgres daría garantía total |
| **Respaldos con `dumpdata`** | Exporta los datos en claro. Solo `pg_dump` |
| **Borrado de usuarios** | Hoy el admin lo permite y `history_user` pasa a `NULL`. Pendiente en RBAC |
| **`runserver` en el contenedor** | Es un servidor de desarrollo; producción necesita gunicorn u otro servidor y `DEBUG=False` |
| **Reglas de nómina sin validar** | Valor hora, carácter salarial de las bonificaciones y bonificación del supervisor |
| **Números de cuenta y `float`** | Hoy no hay guarda contra `float` en cuentas, como sí la hay en cédulas |
| **`.gitscript`** | Tiene errores de sintaxis (por ejemplo `push = $(commit)}`) y no funciona tal cual; está ignorado por git |
| **Nombres de conceptos** | `HDF` y `RNDF` se nombraron según los factores del skill; confirmar con el contador |

| Interfaz web con plantillas Django + HTMX + Alpine, y lógica de negocio solo en modelos/servicios (vistas delgadas) | 6 usuarios y solo navegador por ahora: una sola app es más simple de mantener y aprender. Al dejar la lógica fuera de las vistas, una futura app móvil solo requiere agregar una API (DRF) sobre el mismo backend, sin reescribirlo | API + frontend separado (React/Vue): dos apps y mucho JS para un móvil que hoy no es objetivo. Lógica dentro de las vistas: obligaría a copiar o extraer reglas al crear la API |