---
description: Reglas de negocio y modelo de datos de la nómina del proyecto (Colombia). Úsalo al diseñar o modificar modelos, cálculos de liquidación, el importador de Excel, permisos o los desprendibles PDF/XML.
user-invocable: false
---

# Dominio: nómina del proyecto

## Principio central: ACUERDO vs CUMPLIMIENTO
- Acuerdo (cambia con vigencias): PARAMETRO_LEGAL, HISTORIAL_HONORARIOS, REGLA_BONIFICACION.
  Se CONSULTAN para calcular mientras la liquidación está en BORRADOR.
- Cumplimiento (inmutable): LIQUIDACION en estado CERRADA + sus LINEA_CONCEPTO.
  PDF, XML, reportes y auditoría LEEN solo de aquí. Nunca recalculan.

## Modelo núcleo
PERSONA 1─N CONTRATO (tipo_vinculacion, cargo, fechas ingreso/retiro, valor_honorarios si PRESTACION)
PERSONA 1─N CUENTA_BANCARIA (banco [catálogo], tipo Ahorros/Corriente, numero cifrado TEXT)
CONTRATO 1─N LIQUIDACION N─1 PERIODO ; LIQUIDACION 1─N LINEA_CONCEPTO N─1 CONCEPTO
PARAMETRO_LEGAL (clave, valor, vigente_desde) · IMPORTACION (archivo, usuario, fecha, resultado)
USUARIO (login) es distinto de PERSONA (empleado).
Cada concepto de pago/descuento es una FILA en LINEA_CONCEPTO, nunca una columna nueva.

## Dos vinculaciones (patrón Strategy: una calculadora por tipo)
LABORAL: salario = SMMLV vigente (PARAMETRO_LEGAL) prorrateado por días; auxilio de transporte;
  horas extra/recargos con factores; salud 4% y pensión 4% descontados; bonificación por cargo
  prorrateada por días; descuentos con motivo obligatorio; prestaciones (prima, etc.).
PRESTACION: honorarios pactados en contrato (vía historial con vigencia); sin horas extra,
  sin prestaciones, sin descuentos de nómina; soporte de seguridad social (PILA) adjunto.

## Factores de recargo (son PARAMETRO_LEGAL con vigencia; el dominical sube por ley)
1.00 ord. diurna · 1.25 extra diurna · 1.35 ord. nocturna · 1.75 extra nocturna
1.90 ord. dominical/festiva · 2.15 extra diurna dom/fest · 2.25 nocturna dom/fest · 2.65 extra nocturna dom/fest
Jornada máxima: 42 h semanales.

## PENDIENTE DE VALIDAR con el contador (no implementar como verdad hasta confirmar)
- El Excel calcula valor hora = (salario + auxilio)/30/8.744. Lo usual con 42 h es salario/210 sin auxilio.
- Bonificaciones habituales por cargo: ¿salariales o no salariales? Regla del 40% (Ley 1393/2010).
- Supervisor: bonificación = diferencia para completar un monto fijo superior al mínimo.

## Calidad de datos del Excel histórico (para el importador)
- Fila de encabezado varía (fila 2 en hojas 2025, fila 1 en 2026); columnas van de 21 a 29.
  Mapear por NOMBRE de columna normalizado (strip, mayúsculas, sin tildes), nunca por posición.
- Cargos con variantes (espacios, dobles espacios); valores no listados: Polivalente, Auxiliar,
  Inspector, Conductor; "Inactivo" es estado, no cargo. Normalizar contra catálogo.
- Bancos con espacios finales; número de cuenta mezcla int y str → guardar como TEXT.
- Celdas con fórmulas en datos de entrada (ej. días = "=30-26"), notas sueltas, #REF!,
  columnas auxiliares fuera de la tabla → marcar fila como "requiere revisión".
- Leer con openpyxl dos veces: data_only=True (valores cacheados = oráculo para tests del
  motor de cálculo) y data_only=False (detectar fórmulas en celdas de entrada).
- Hojas que no son nómina mensual (acta, liquidación planilla, ajustes SS): ignorar en MVP.
- El periodo lo confirma el usuario al importar; avisar si no coincide con nombre de hoja/archivo.
- Las cédulas del Excel llegan como int; nunca dejar que pasen por float (pierde dígitos y deja
  "1234567.0"). `normalizar_documento()` acepta int/str y lanza ValueError si recibe float: el
  importador debe convertir a int al leer la celda, no tragarse el error.
