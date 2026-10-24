# Fase 1 — Entorno Docker (2026-10-23)

## Qué se hizo
- `docker-compose.yml` con `db` (postgres:16) y `web` (Django 5.2.18, Python 3.12).
- Proyecto Django `config` y app vacía `nomina`.
- `settings.py` lee todo del entorno: `DJANGO_SECRET_KEY` (obligatoria), `DJANGO_DEBUG`,
  `DJANGO_ALLOWED_HOSTS`, `POSTGRES_*`. Idioma `es-co`, zona `America/Bogota`.

## Decisiones
- **Podman + docker-compose (oficial) + `podman.socket`** en vez de podman-compose: el soporte
  de `depends_on: condition: service_healthy` es más fiable. Docker no está instalado.
- **`userns_mode: keep-id`**: en Podman rootless el usuario del host es root dentro del
  contenedor; keep-id hace que el UID 1000 del host coincida con el usuario `app` (no root)
  y pueda escribir en el bind mount.
- **`:Z` en el bind mount**: SELinux está en Enforcing en Fedora.
- **Postgres sin `ports:`**: solo accesible por la red interna del compose.
- **Imágenes con nombre completo** (`docker.io/library/...`): Podman no adivina el registro.
- **psycopg 3.3.6** (no 3.2.x): última estable, compatible con Django 5.2.
- Healthcheck de `web` con Python (la imagen slim no trae curl).

## Verificación realizada
- `db` y `web` en estado healthy (`podman inspect`; `compose ps` no lo muestra en Podman).
- `migrate` OK contra Postgres; `whoami` → `app`; nada escuchando en 5432 del host.
- `http://localhost:8000` → 200, página de bienvenida de Django en español.
