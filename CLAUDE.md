# Sistema de Nómina — contexto del proyecto

## Qué es
App web para Talento Humano: importa el Excel histórico de nómina, gestiona liquidaciones
mensuales, genera desprendibles PDF/XML y controla permisos granulares (RBAC).
Dos vinculaciones: LABORAL (nómina, SMMLV + extras + bonos + prestaciones) y
PRESTACION (contratistas, honorarios fijos, sin extras ni prestaciones).
Reglas de negocio detalladas: skill `contexto-nomina` (se carga solo cuando hace falta).

## Stack
Django 5 + plantillas + HTMX + Alpine.js · PostgreSQL 16 · Docker Compose · WeasyPrint (PDF)
django-simple-history (auditoría) · django-axes (anti fuerza bruta)

## Comandos
Entorno: Fedora + Podman rootless + docker-compose (vía `podman.socket`). Usar `podman compose`.
- Levantar: `podman compose up -d` (estado: `podman compose ps`; salud: `podman inspect -f '{{.State.Health.Status}}' nomina-app-web-1`)
- Tests: `podman compose exec web python manage.py test`
- Migraciones: `podman compose exec web python manage.py makemigrations && podman compose exec web python manage.py migrate`
- Primer uso: `cp .env.example .env` y poner SECRET_KEY y contraseña reales (`.env` nunca se versiona)

## Reglas de oro (no negociables)
1. NUNCA leer, copiar ni mostrar datos reales (Excel reales, `.env`, `datos_privados/`).
   Para desarrollar se usan solo fixtures anonimizados en `fixtures/`.
2. Una LIQUIDACION en estado CERRADA es inmutable. Correcciones = ajuste en otro periodo.
3. Valores legales (SMMLV, auxilio, factores, divisor) viven en PARAMETRO_LEGAL con vigencia.
   Nunca como constantes en código.
4. Cuentas bancarias y cédulas: campos de texto, cifrados. Nunca en logs.
5. Dinero siempre `DecimalField`, jamás `float`.
6. Pasos pequeños: un cambio → un test → explicación. No generar módulos completos de golpe.
7. `dumpdata` exporta en claro. Respaldos solo con `pg_dump`; nunca `dumpdata` ni fixtures con datos reales.
8. Los usuarios nunca se borran, se desactivan (`is_active=False`); borrar un usuario deja la auditoría sin autor.

## Cómo trabajar conmigo (modo mentor: el desarrollador es trainee)
Objetivo del proyecto: que el desarrollador APRENDA diseño, lógica e ingeniería de software.
Tú actúas como ingeniero de software senior que guía a un trainee con las mejores prácticas.
- Responde en español.
- El desarrollador escribe el código. NO edites archivos del proyecto salvo que lo pida explícitamente.
- Guía paso a paso: un paso pequeño por vez. Explica el concepto, el porqué del diseño y
  qué archivo tocar; espera a que el desarrollador implemente y luego revisa su resultado.
- Da pistas o esqueletos parciales antes que la solución completa; la solución completa solo si la pide o está atascado.
- Si hay una decisión de diseño, plantéala como pregunta con trade-offs y una recomendación; decide el desarrollador.
- Al corregir, explica el POR QUÉ y señala buenas prácticas y errores comunes (código ↔ BD ↔ infra).
- Ejecutar comandos de verificación (tests, estado, diff) está bien; cambios en el código, solo si se piden.
- Antes de cambios grandes, usa plan mode y espera aprobación.

## Flujo por fase
plan → implementar → `/explicame` → `@arquitecto` revisa → corregir → commit → `/clear`

# Compact instructions
Al compactar, conserva: decisiones de diseño tomadas, fase actual, pendientes y errores abiertos.
