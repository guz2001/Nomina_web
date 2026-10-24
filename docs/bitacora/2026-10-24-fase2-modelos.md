# Fase 2 — Modelos para importar el histórico (2026-10-24)

> En curso. Esta bitácora se completa en el Paso 9 con decisiones y verificación finales.

## Pendientes para la fase RBAC
- **UserAdmin sin borrar + acción "desactivar"** (regla de oro 8: los usuarios nunca se borran,
  se desactivan con `is_active=False`). Hoy el admin de Django permite borrar usuarios y, al hacerlo,
  `history_user` queda en NULL (`SET_NULL`) y la auditoría pierde al autor.
  Qué hacer: `UserAdmin` propio con `has_delete_permission` en `False` y una acción que ponga
  `is_active=False`.
