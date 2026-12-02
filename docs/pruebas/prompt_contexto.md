# Prompt usado para generar `contexto_pruebas.md`

> **Nota de honestidad:** el texto original del prompt no se conservó. Este archivo lo **reconstruye** a partir del prompt de la práctica del Tema 10, del criterio C1 del examen final y de la estructura del documento resultante (`docs/pruebas/contexto_pruebas.md`, generado el 2026-11-30 con Claude Code, rama `feat/entrega-2p`). Refleja lo que se pidió, no una copia literal.

## Prompt

Eres un ingeniero de pruebas que trabaja con Claude Code en el repositorio de «Riesgo Robos en León» (plataforma que estima un índice de riesgo de robos reportados por colonia y periodo, con un módulo CRUD de «accidentes»). Todavía **no vas a escribir casos de prueba**: tu tarea es reunir el contexto que los casos necesitan.

**Qué leer (solo lectura; no cambies código ni datos):**
- `CLAUDE.md`, `README.md`, el plan del proyecto (`docs/planProyecto.docx`; extrae su texto), `docs/reglas_negocio.md`, `docs/solicitudes_cambio.md`, `docs/pendientes.md`, `docs/seguridad.md`, `docs/pruebas.md` y el diccionario/diseño de la API (`Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md`).
- Para los datos y la cobertura: `api/app/seed.py`, `api/app/tests/` y `scripts/prueba_*.sh`.
- No leas `.env` ni archivos con secretos.

**Qué entregar, en un solo archivo `docs/pruebas/contexto_pruebas.md`, en español:**
1. **Tabla de requisitos.** Una fila por requisito con: clave estable (`RN1`, `SC-001`, `VAL-01`, `NF-01`…; sin claves que contengan a otras), descripción, si se observa en UI o solo en API y **el documento que la respalda**. La fuente debe ser un documento, no el código; si algo solo existe en el código, dilo.
   - Reglas de negocio.
   - Solicitudes de cambio visibles para el usuario (marca las que no cambian nada visible).
   - Validaciones del formulario.
   - Al menos un requisito no funcional (disponibilidad, seguridad, privacidad, transparencia del modelo).
2. **Datos de prueba disponibles:** usuarios y roles del seed, catálogos, volumen de datos, y lo que hay que preparar a mano.
3. **Cobertura automatizada actual:** qué cubren `pytest` y los scripts, con sus cifras, y los **huecos**.
4. **Dudas y contradicciones entre documentos.** Lista las decisiones que hay que tomar antes de probar y las contradicciones; no las resuelvas por tu cuenta, plantéalas.

**Restricciones:** no inventes requisitos que no estén en un documento; cita el archivo. Distingue lo que se ve en pantalla de lo que solo existe en la API. Las pruebas no deben depender de la base real.

## Cómo se usó el resultado

El responsable resolvió las dudas (sección 5 de `contexto_pruebas.md`) y con ese contexto se diseñó la matriz `docs/pruebas/matriz_pruebas_sistema.xlsx` (30 casos, plantilla del Tema 10).
