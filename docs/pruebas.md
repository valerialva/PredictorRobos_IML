# Pruebas del flujo completo (front + API real)

> **Nota (2026-11-02):** este recorrido y sus capturas se hicieron **antes** de agregar la autenticación. Hoy cada página exige iniciar sesión (`login.html`) y los botones dependen del rol; las capturas corresponden al rol de administrador de datos, que ve todo. La verificación de la autenticación (los tres roles, 401/403 y token inválido) está en [pendientes.md](pendientes.md), riesgo R1, y se repite con `scripts/prueba_api.sh`.

Recorrido manual en el navegador contra el stack real (`docker compose up`: `web`, `api`, `db`) en `http://localhost:8080`, el 2 de noviembre de 2026. Las capturas están en [`docs/pruebas/`](pruebas/).

**Resultado: los 11 pasos pasan.** Antes de esta ronda había dos desviaciones (pasos 5 y 11); los cambios que las corrigen están al final.

| # | Paso | Resultado |
|---|------|-----------|
| 1 | Mapa, ranking y aviso de datos simulados | Pasa |
| 2 | Botón «Listado de accidentes» | Pasa |
| 3 | Listado con paginación y filtros | Pasa |
| 4 | Crear accidente por encuesta | Pasa |
| 5 | Fecha de mañana rechazada | Pasa |
| 6 | Modificar e historial | Pasa |
| 7 | Eliminar sin motivo / con motivo | Pasa |
| 8 | Restaurar con confirmación | Pasa |
| 9 | Detalle de id inexistente (404) | Pasa |
| 10 | Sin calle ni datos personales | Pasa |
| 11 | API detenida, error y Reintentar | Pasa |

---

## 1. Mapa, ranking y aviso visible

![Mapa y ranking](pruebas/01-mapa-ranking-aviso.jpg)

`index.html` carga el mapa con un punto por colonia (1082 colonias activas), el ranking ordenado por índice simulado y, arriba, el aviso «Datos de riesgo simulados». El encabezado indica el modelo simulado (`BASELINE_PROMEDIO`).

## 2. Botón que lleva al listado

![Listado de accidentes](pruebas/02-listado-accidentes.jpg)

El botón «Listado de accidentes» abre `accidentes.html`. Se ven los registros del seed (56 622 en ese momento), más recientes primero, con filtros, estado y acciones por fila.

## 3. Filtros y paginación

![Filtros por colonia, tipo y fecha](pruebas/03a-filtros-colonia-tipo-fecha.jpg)

Filtro combinado: colonia «Zona Centro», tipo «ROBOS DIVERSOS», del 01/08/2026 al 31/08/2026. Devuelve 9 resultados, igual que la consulta directa a la API.

![Paginación](pruebas/03b-paginacion-pagina-2.jpg)

Sin filtros, «Siguiente» lleva a la página 2 de 2832 («Mostrando 21–40 de 56622 registros»).

## 4. Crear un accidente por encuesta

![Formulario de alta](pruebas/04a-crear-formulario.jpg)

Formulario «Registrar accidente» con fecha de hoy (02/11/2026), tipo «ROBO A NEGOCIO», colonia «Zona Centro» y forma de acción «Sin violencia». No pide calle ni datos personales.

![Registro nuevo en la lista](pruebas/04b-crear-en-lista.jpg)

Al guardar aparece el aviso «Accidente registrado.» y el nuevo registro (#56698, origen Encuesta) queda primero en la lista sin recargar a mano.

## 5. Fecha de mañana rechazada

![Fecha futura rechazada](pruebas/05-fecha-futura-rechazada.jpg)

Con fecha 03/11/2026 el formulario no guarda y muestra «La fecha del hecho no puede ser futura.». La validación se hace en el navegador y la API vuelve a validar: si el rechazo llegara desde ella (422), el front muestra «No puede ser una fecha futura.» (sin el nombre del campo).

## 6. Modificar y ver historial

![Modificar accidente](pruebas/06a-modificar-formulario.jpg)

Se abre «Modificar accidente #56698» con los datos actuales. Solo se pueden corregir fecha, tipo, colonia y forma de acción. Aquí se cambia a «Con violencia».

![Historial](pruebas/06b-historial-valor-anterior-y-nuevo.jpg)

El historial muestra la modificación con el valor anterior y el nuevo («Forma de acción: Sin violencia → Con violencia») y, debajo, el alta original.

## 7. Eliminar: sin motivo no deja, con motivo sí

![Eliminar sin motivo](pruebas/07a-eliminar-sin-motivo-bloqueado.jpg)

Al intentar eliminar sin motivo el modal no se cierra y avisa «El motivo es obligatorio: mínimo 5 caracteres.». No se envía nada a la API.

![Eliminado con motivo](pruebas/07b-eliminado-con-motivo-sale-del-listado.jpg)

Con motivo («Registro de prueba E2E») se hace el borrado lógico: aparece el aviso y el registro #56698 sale del listado normal (56 623 → 56 622).

![Solo eliminados](pruebas/07c-solo-eliminados.jpg)

Con el filtro «Solo eliminados» la lista muestra únicamente registros eliminados (16), entre ellos #56698, con estado «Eliminado» y acciones de detalle, historial y restaurar.

## 8. Restaurar (con confirmación)

![Confirmación de restauración](pruebas/08a-restaurar-confirmacion.jpg)

Restaurar ya no es inmediato: abre el modal «Restaurar accidente #56698» con Cancelar y Restaurar.

![Registro restaurado](pruebas/08b-restaurado-vuelve-al-listado.jpg)

Tras confirmar, el registro vuelve al listado normal como «Vigente» (56 623 registros).

## 9. Detalle de un id que no existe

![Error 404 en español](pruebas/09-detalle-id-inexistente-404.jpg)

Al abrir el detalle del id 99999999 la API responde 404 y el modal muestra «No existe el accidente 99999999.» en español, sin pantalla rota. (La interfaz no permite teclear un id; la prueba se hizo invocando el detalle desde la consola.)

## 10. Sin calle ni datos personales

![Detalle de un registro](pruebas/10-detalle-sin-calle-ni-datos-personales.jpg)

El detalle solo muestra fecha, tipo, colonia, estado de la colonia, forma de acción, origen, estado y marcas de tiempo. Las respuestas de la API (`accidentes`, `historial`, `colonias`) tampoco traen calle ni datos personales; lo único referido a personas es un id de usuario en el historial («Usuario #3»).

## 11. API detenida y Reintentar

![Estado de error](pruebas/11a-api-detenida-error-reintentar.jpg)

Con `docker compose stop api` y recarga, la página muestra «Error del servidor. Intente de nuevo en un momento.» con el botón «Reintentar» en el ranking y en el mapa. El error aparece en unos 3 s (antes tardaba ~40 s).

![Recuperación](pruebas/11b-reintentar-recupera.jpg)

Tras `docker compose start api`, «Reintentar» recarga ranking, mapa y modelo sin recargar la página.

## 12. SC-001: marca «requiere verificación»

Verificado el 2026-11-02 en el navegador como `analista@ejemplo.mx`, contra el stack real: alta con la casilla marcada (aparece el chip «Requiere verificación» junto a la fecha), filtro «Verificación = Requiere verificación» (1 resultado), modificación que desmarca (el filtro queda en 0) e historial con «Requiere verificación: Sí → No». En la API, `scripts/prueba_api.sh` (sección SC-001) pasa completo; antes de implementar fallaban 23 comprobaciones. El registro de prueba #56716 quedó eliminado (borrado lógico).

---

## 13. SC-005: riesgo del modelo activo (2026-11-03)

Los pasos 1 a 12 se hicieron con el riesgo simulado; el paso 1 («Mapa, ranking y aviso visible») describe esa versión. Desde SC-005 el dashboard lee el modelo activo.

- **API:** `scripts/prueba_riesgo.sh` (156 comprobaciones). Crea la base `riesgo_robos_test`, levanta `api_test` (perfil `test`, puerto 8001), carga el seed y predicciones sintéticas (`scripts/datos_prueba_riesgo.sql`) y prueba los cinco endpoints: 401, 404 y 422; fecha por defecto y `granularidad=dia` por defecto; que no se expone calle ni registros; series que solo cuentan vigentes; la bandera de datos modificados tras un alta, una modificación, una eliminación, una restauración y una carga de lote; que día y semana pueden estar activos a la vez, y los casos de un solo modelo y de ninguno. No toca la base real.
- **Regresión:** `scripts/prueba_api.sh` pasa con los endpoints nuevos y sin los simulados.
- **Front, verificado en el navegador** contra la API de prueba (`web_test`, `http://localhost:8081`), como `MANDO`:
  1. Con día y semana activos: ficha con modelo, versión, fecha de entrenamiento, datos hasta, rango de predicciones, advertencias y aviso de modelo posiblemente desactualizado; vista Día con el selector de fecha limitado al rango; vista Semana con el selector en rangos de lunes a domingo (`9 feb 2026 – 15 feb 2026`) y la ficha indicando «Vista: Semana (lunes a domingo)».
  2. Al elegir una colonia: tarjetas del índice y de la posición con borde punteado y etiqueta «Estimado», tendencia («sube (+50 puntos contra la predicción anterior)»), histórico de robos en barras sólidas y la leyenda de niveles con la diferencia entre estimado e histórico. Sin errores en la consola.
  3. Con solo el modelo de semana activo: se elige solo la semana y Día queda desactivado con «Sin modelo activo para esta granularidad».
  4. Sin ningún modelo activo: la ficha dice «No hay un modelo activo», los dos botones quedan desactivados y la lista muestra las colonias con «Sin modelo: solo histórico».

**Límite:** en la base real las versiones 34 y 35 siguen inactivas, así que ahí el dashboard muestra el estado sin modelo. Activarlas es un paso aparte (`pipeline.activar`, SC-004).

## Cambios hechos para cerrar las desviaciones

- **Paso 11:** `web/nginx.conf` agrega `proxy_connect_timeout 3s;` (la API caída responde 504 en ~3 s) y `web/js/api.js` corta las peticiones a los 15 s con un mensaje en español.
- **Paso 5:** `web/js/api.js` quita el prefijo `campo:` de los errores de la API y capitaliza el mensaje.
- **Solicitado aparte:** filtro «Solo eliminados» (parámetro `solo_eliminados` en `GET /v1/accidentes`) y confirmación al restaurar.

## Observaciones

- Los archivos estáticos del front pueden quedar en la caché del navegador tras un despliegue (en la prueba hizo falta recargar para ver el `api.js` nuevo). No hay cabeceras de caché en `nginx.conf`.
- Quedaron en la BD los registros de prueba #56697 y #56698 (origen Encuesta, vigentes).

---

# Comparación: prototipos vs pantallas reales

Se compararon, a 1440 px de ancho, `prototipo/mapaPrincipal.html` contra `http://localhost:8080/` y `prototipo/registrosRobos.html` contra `http://localhost:8080/accidentes.html`. En el mapa se seleccionó San Miguel en ambos lados. Los prototipos son maquetas con datos de ejemplo: no se despliegan y no llaman a la API.

## Cómo leer las decisiones

- **Esperada:** la diferencia viene de una regla del proyecto (CLAUDE.md o el plan) o de algo que aún no existe en la API, el modelo o la cartografía. No se toca; lo que falta queda como pendiente o solicitud de cambio.
- **Corregida:** se cambió el front para acercarlo al prototipo. **En esta revisión no hubo ninguna** (ver «Resumen»).
- **Descartada:** el prototipo difiere, pero la pantalla real se queda como está porque el control actual funciona mejor, usa la terminología del proyecto o el cambio no aporta.

## Capturas lado a lado (prototipo | real)

**Mapa: vista principal**

| Prototipo | Real |
|---|---|
| ![Mapa, prototipo](pruebas/comparacion/mapa-prototipo.jpg) | ![Mapa, real](pruebas/comparacion/mapa-real.jpg) |

**Mapa: leyenda, metodología y fondo de las listas**

| Prototipo | Real |
|---|---|
| ![Leyenda, prototipo](pruebas/comparacion/mapa-leyenda-prototipo.jpg) | ![Leyenda, real](pruebas/comparacion/mapa-leyenda-real.jpg) |

**Registros: listado**

| Prototipo | Real |
|---|---|
| ![Registros, prototipo](pruebas/comparacion/registros-prototipo.jpg) | ![Listado, real](pruebas/comparacion/registros-real.jpg) |

**Registros: crear**

| Prototipo | Real |
|---|---|
| ![Crear, prototipo](pruebas/comparacion/crear-prototipo.jpg) | ![Crear, real](pruebas/comparacion/crear-real.jpg) |

**Registros: eliminar** (la captura real muestra el aviso de motivo obligatorio)

| Prototipo | Real |
|---|---|
| ![Eliminar, prototipo](pruebas/comparacion/eliminar-prototipo.jpg) | ![Eliminar, real](pruebas/comparacion/eliminar-real.jpg) |

## Tabla de diferencias: mapa

| # | Diferencia | Prototipo | Real | Decisión | Motivo |
|---|---|---|---|---|---|
| M1 | Aviso de datos simulados | No lo tiene | Banner ámbar «Datos de riesgo simulados» arriba | Esperada | CLAUDE.md: toda pantalla con datos de riesgo simulados lo indica de forma visible. |
| M2 | Marca de simulación en cifras y encabezado | «Última actualización de datos: 14 Oct 2024» | «Modelo simulado: BASELINE_PROMEDIO», índice «(simulado)» | Esperada | Mismo motivo que M1. |
| M3 | Representación del mapa | Polígonos de colonias | Un punto por colonia (1082) | Esperada | El coroplético exige `cartografia_validada`; hoy no hay cartografía validada. |
| M4 | Cifras del detalle | 78/100, «#1 de 186», «34 incidentes» | 74.1/100, «#2 de 8», «0 reportados» | Esperada | El front no inventa datos; muestra lo que devuelve la API. |
| M5 | Nombres en la leyenda | «Insuficientes / Sin reporte» | «Sin dato / Sin predicción» | Esperada | Reflejan el estado real de la API (colonia sin predicción). |
| M6 | Filtro de zona y etiqueta de zona en cada tarjeta | Todas/Norte/Sur/Oriente/Poniente y «Zona Sur» | No existe | Esperada | La API no tiene macrozonas; queda como solicitud de cambio. |
| M7 | Variación «+12% vs. semana anterior» | En ranking y detalle | No existe | Esperada | La API no entrega variación entre periodos. |
| M8 | Pestañas «Robos históricos» y «Cambio vs. periodo anterior» | Tres modos del mapa | Un solo modo (riesgo estimado) | Esperada | Dependen de endpoints que no existen. |
| M9 | Selector de tipo de robo en el ranking | Lo tiene | No existe | Esperada | La predicción no viene desglosada por tipo. |
| M10 | Búsqueda por macrozona | «Buscar colonia o macrozona…» | «Buscar colonia…» | Esperada | Consecuencia de M6. |
| M11 | Detalle: tendencia 12 meses, desglose por tipo con barras, comparación de periodos | Tres bloques con datos | «Composición por tipo de robo» (vacía) y variables simuladas | Esperada | Sin series históricas por colonia en la API. |
| M12 | Variables con mayor peso | Pesos con signo (+34%) | Pesos relativos (41 %, 33 %, 26 %) | Esperada | Vienen tal cual de `variables_influyentes` (simulado). |
| M13 | Tarjetas del ranking | Tres elementos (zona, índice, variación) | Dos líneas (índice) | Esperada | Consecuencia de M6 y M7. |
| M14 | Contenido del ranking | 10 colonias, todas con dato | 8 con dato y ~1074 «Sin dato» | Esperada | Hay un punto por colonia y el panel debe poder encontrarlas todas. |
| M15 | Chip sobre el mapa | «Riesgo estimado» | «Riesgo estimado (simulado) · un punto por colonia» | Esperada | Aclara la simulación y la unidad del mapa. |
| M16 | Botón «Registros de robos» en el encabezado | Presente | «Listado de accidentes» | Descartada | En UI/API se dice «accidentes» (CLAUDE.md). |
| M17 | Etiquetas de colonia sobre el mapa | Todas las colonias del dibujo | Solo las 8 con dato | Descartada | Rotular ~1082 puntos saturaría el mapa. |
| M18 | Selector de periodo del encabezado | Píldora «Semana 42 · 14 - 20 Oct, 2024» | `input date` nativo | Descartada | El control nativo funciona y es accesible; la píldora es solo maqueta. |
| M19 | Título del encabezado | Se parte en dos líneas | Una línea | Descartada | Efecto del ancho disponible, sin impacto funcional. |
| M20 | Pie de la lista del ranking | «Datos sujetos a subregistro oficial · Periodo actual» | «Semana · 27 oct 2026 al 2 nov 2026» | Descartada | El subregistro ya se avisa en el banner y en «Metodología». |

## Tabla de diferencias: registros

| # | Diferencia | Prototipo | Real | Decisión | Motivo |
|---|---|---|---|---|---|
| R1 | Eliminar | «Acción destructiva permanente», ID a escribir, «Eliminar definitivamente» | Borrado lógico con motivo obligatorio (5-200), restaurable | Esperada | El plan exige borrado lógico con motivo; ya estaba registrado como discrepancia del prototipo. |
| R2 | Aviso de privacidad | No lo tiene | «Los registros no incluyen calle ni datos personales…» | Esperada | El front nunca muestra calle ni datos personales. |
| R3 | Terminología | «Registros de robos», «expedientes», «delito» | «Accidentes», «Listado de accidentes», «Tipo de robo» | Esperada | En UI/API el término es «accidentes» (CLAUDE.md). |
| R4 | Identificador | `#RB-2024-0912` | `#56698` | Esperada | El id viene de la API. |
| R5 | Resumen del periodo | 4 tarjetas (filtro, casos, con y sin violencia) | No existe | Esperada | La API no devuelve conteos por forma de acción. |
| R6 | Botón de descarga y buscador dentro de la tabla | Presentes | No existen | Esperada | Sin endpoint de exportación ni parámetro de búsqueda. |
| R7 | Columnas Origen y Estado | No existen | Origen (Fiscalía/CSV/Encuesta) y Estado (Vigente/Eliminado) | Esperada | El plan define origen de registros y borrado lógico. |
| R8 | Extras de la real | Sin equivalente | Historial, restaurar con confirmación, «Solo eliminados», estados de carga y de error con «Reintentar» | Esperada | Requisitos del plan y de CLAUDE.md que el prototipo no cubría. |
| R9 | Navegación superior y título | «Registros de robos» / «Registros de robos reportados · Módulo de Datos» | «Listado de accidentes» / «Listado de accidentes · Módulo de datos» | Descartada | Mismo criterio de terminología que R3. |
| R10 | Pestañas Consultar/Crear/Editar/Eliminar | Cuatro modos | Botón «Registrar accidente» y acciones por fila | Descartada | En la real las acciones van sobre el registro; no hace falta un modo. |
| R11 | Filtro de fecha | «Año» y «Mes» + «Ver registros» | «Desde» y «Hasta» + «Filtrar», más colonia, tipo, origen y colonia asignada | Descartada | El rango cubre el mes completo y es más flexible. |
| R12 | Fecha al crear | Tres selects (día, mes, año) | Un `input date` con máximo hoy | Descartada | El control nativo valida fecha no futura y es más rápido. |
| R13 | Columnas de fecha | Día, Mes y Año separados | «Fecha del hecho» | Descartada | Una sola columna es más legible. |
| R14 | Selector de colonia | Campo con icono de ubicación | `select` simple | Descartada | Funcional con ~1082 colonias; sin cambio de comportamiento. |
| R15 | Iconos de acción | Editar y eliminar | Ver, editar, historial y eliminar/restaurar | Descartada | Cada icono corresponde a una acción real. |
| R16 | Indicador «Base sincronizada · 12 registros en base» | Presente | No existe | Descartada | El total ya aparece en el badge de resultados. |
| R17 | Pie de la tabla | «Mostrando 2 registros de Septiembre 2024» | «Mostrando 21–40 de 56622 registros» con paginación real | Descartada | Con 56 mil registros hace falta paginación. |

## Resumen

| Decisión | Mapa | Registros | Total |
|---|---|---|---|
| Esperada | 15 | 8 | 23 |
| Corregida | 0 | 0 | 0 |
| Descartada | 5 | 9 | 14 |
| **Total** | **20** | **17** | **37** |

No se corrigió ninguna: las diferencias esperadas dependen de la API, el modelo o la cartografía, y las que sí se pueden hacer en el front son preferencias de la maqueta que el proyecto ya sustituyó (terminología, controles nativos). Si se quiere acercar alguna fila descartada al prototipo (por ejemplo M18, la píldora de semana, o R14, el selector de colonia), el cambio es pequeño y se puede pedir por número de fila.

## Pendientes que salen de la tabla (solicitudes de cambio)

- Macrozonas por colonia en la API (M6, M10).
- Variación entre periodos y series históricas por colonia (M7, M8, M11).
- Predicción desglosada por tipo de robo (M9).
- Conteos agregados por forma de acción y exportación de registros (R5, R6).
- Cartografía validada de colonias para el mapa coroplético (M3).

## Límites de esta comparación

Se comparó a 1440 px. No se probó responsive ni el modal de editar del prototipo, ni se activaron las pestañas internas del prototipo. Los archivos del prototipo se abrieron como instantánea estática.
