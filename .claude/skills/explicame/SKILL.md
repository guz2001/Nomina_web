---
description: Explica en formato de mentor los cambios recientes del proyecto y los registra en la bitácora de aprendizaje.
disable-model-invocation: true
argument-hint: "[tema opcional]"
---

## Cambios sin commit
!`git diff HEAD --stat`

!`git diff HEAD`

## Instrucciones
Explícale al desarrollador (está aprendiendo, se dispersa con muros de texto) los cambios
de arriba. Si se pasó un tema en $ARGUMENTS, céntrate en ese tema.
Si el diff está vacío, explica el último commit (`git show --stat HEAD`).

Formato, en español y corto:
1. **🧭 Dónde estamos** (1 línea): fase y objetivo.
2. **⚡ Qué cambió, por capa**: Código / Base de datos / Infraestructura. Solo las capas
   que aplican, 1-3 líneas cada una. Incluye un mini diagrama ASCII si ayuda.
3. **🤔 Por qué así**: la decisión de diseño principal y qué alternativa se descartó.
4. **⚠️ Ojo en producción**: 1 bullet con lo que suele romperse aquí.
5. **🎯 Comprueba que entendiste**: UNA pregunta corta (no la respondas).

Después, guarda la misma explicación en `docs/bitacora/AAAA-MM-DD-<tema-corto>.md`
(usa la fecha de hoy) para que el desarrollador pueda repasarla después.
