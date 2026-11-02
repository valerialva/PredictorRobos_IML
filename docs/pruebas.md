# Pruebas del flujo completo (front + API real)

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

---

## Cambios hechos para cerrar las desviaciones

- **Paso 11:** `web/nginx.conf` agrega `proxy_connect_timeout 3s;` (la API caída responde 504 en ~3 s) y `web/js/api.js` corta las peticiones a los 15 s con un mensaje en español.
- **Paso 5:** `web/js/api.js` quita el prefijo `campo:` de los errores de la API y capitaliza el mensaje.
- **Solicitado aparte:** filtro «Solo eliminados» (parámetro `solo_eliminados` en `GET /v1/accidentes`) y confirmación al restaurar.

## Observaciones

- Los archivos estáticos del front pueden quedar en la caché del navegador tras un despliegue (en la prueba hizo falta recargar para ver el `api.js` nuevo). No hay cabeceras de caché en `nginx.conf`.
- Quedaron en la BD los registros de prueba #56697 y #56698 (origen Encuesta, vigentes).
