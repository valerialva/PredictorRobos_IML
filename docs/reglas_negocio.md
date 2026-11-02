# Reglas de negocio (RN)

Reglas que la API impone sobre accidentes (`robo_reportado`). Numeración tomada de los comentarios del código; el plan (`docs/planProyecto.docx`) sigue siendo la fuente de verdad del alcance.

| RN | Regla | Dónde se impone | Origen |
|---|---|---|---|
| RN1 | El borrado es lógico y exige motivo (5–200 caracteres). | `DELETE /accidentes/{id}` | Plan |
| RN2 | Toda escritura (crear, modificar, eliminar, restaurar) deja una fila en `historial_robo` en la misma transacción, con el usuario que actuó. | `routers/accidentes.py` | Plan |
| RN3 | Solo los 5 campos de la encuesta son editables; no se admite calle ni datos personales (`extra="forbid"`). | `schemas.py` | Plan; 4 → 5 campos con SC-001 |
| RN4 | Un accidente eliminado no puede modificarse (409); primero debe restaurarse. Y no se restaura si su colonia o su tipo de robo están inactivos (409): primero se reactivan. | `PATCH` y `POST /accidentes/{id}/restaurar` | SC-002 |

Notas de RN4:

- La primera parte ya la cumplía la API antes de SC-002 (`PATCH` sobre eliminado → 409); SC-002 la formaliza y añade la prueba «modificar tras restaurar».
- La segunda parte cierra un hueco: `POST` rechaza colonias y tipos inactivos (422), pero `restaurar` no lo revisaba.
- Los registros con `id_colonia` nulo (colonia sin validar) se restauran sin revisar colonia.
