# azure/ — Despliegue de «Riesgo Robos en León» en Azure

Proveedor: **Microsoft Azure** (VM Linux con Docker Compose). Decisiones, problemas y costo: [`despliegue_azure.md`](despliegue_azure.md).

## URLs públicas

| Qué | URL |
|---|---|
| Front end | http://68.211.149.2/ |
| Documentación de la API (Swagger) | http://68.211.149.2/api/docs |
| OpenAPI (JSON) | http://68.211.149.2/api/openapi.json |
| Salud de la API | http://68.211.149.2/api/health |

Solo el puerto 80 es público (nginx). `api` y `db` quedan dentro de la red de Docker.

## Recursos

| Recurso | Nombre |
|---|---|
| Grupo de recursos | `rg-robos-leon` |
| VM (Ubuntu 22.04, `Standard_B2as_v2`, `chilecentral`) | `vm-robos` |

## Despliegue repetible (3 pasos)

| # | Dónde | Comando |
|---|---|---|
| 1 | Cloud Shell | `bash azure/scripts/01_crear_vm.sh` — grupo de recursos, VM, puerto 80 y etiquetas |
| 2 | VM | `bash azure/scripts/02_desplegar_vm.sh` — instala Docker, clona, genera `.env` con secretos y levanta el stack |
| 3 | Cloud Shell | `PROFESOR_EMAIL=... bash azure/scripts/03_gobierno.sh` — rol de Lector, etiquetas y presupuesto con alertas |

Actualizar tras un cambio de código (en la VM): `bash azure/scripts/04_actualizar_vm.sh`.

## Gobierno y costos (criterio A4)

- **Rol de Lector** del profesor sobre `rg-robos-leon`: paso 3.
- **Convención de nombres:** `<tipo>-<proyecto>`: `rg-robos-leon`, `vm-robos`, `vm-robos-ip`, `vm-robos-nsg` (el sufijo es el tipo de recurso de Azure).
- **Etiquetas** en el grupo de recursos y la VM: `proyecto=robos-leon`, `curso=ingenieria-software`, `entorno=examen`, `responsable=<matrícula>`.
- **Presupuesto** mensual con alertas al 50, 80 y 100 %: paso 3 (o portal: *Cost Management + Billing → Budgets*).
- Evidencia: capturas en `docs/evidencias/nube/` (carpeta `08_Nube/capturas/` de la entrega).

## Lo que no se versiona

El `.env` real (se genera en la VM con `openssl rand`, `chmod 600`) y el token de GitHub usado para clonar.
