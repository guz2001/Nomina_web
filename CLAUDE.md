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

## Cómo trabajar conmigo (el desarrollador está aprendiendo)
- Responde en español.
- Antes de cambios grandes, usa plan mode y espera aprobación.
- Al terminar cada cambio, explica en 3-5 líneas QUÉ cambió y POR QUÉ (código ↔ BD ↔ infra).
- Si hay una decisión de diseño, plantéala como pregunta antes de decidirla tú.

## Flujo por fase
plan → implementar → `/explicame` → `@arquitecto` revisa → corregir → commit → `/clear`

# Compact instructions
Al compactar, conserva: decisiones de diseño tomadas, fase actual, pendientes y errores abiertos.
