# Despliegue en Azure: «Riesgo Robos en León»

## Objetivo

El profesor pidió llevar el Docker de la aplicación a la nube con la cuenta de estudiante de Azure. El instructivo recibido (Guía Claude Code, bloques 1 y 2) describe cómo armar el proyecto en local con Docker y no cubre Azure. De ese instructivo se tomó el formato de trabajo: prompt, qué observar, verificación y bitácora.

## Resultado

- La aplicación corre en una VM de Azure en `http://68.211.149.2/`.
- Los tres contenedores (`web`, `api`, `db`) se levantan con el mismo `docker-compose.yml` más un override de producción.
- Solo el puerto 80 es público. `api` (8000) y `db` (5433) no publican puertos.
- Usuarios de ejemplo: `mando@ejemplo.mx`, `analista@ejemplo.mx` y `admin@ejemplo.mx`. La contraseña es el valor de `SEED_PASSWORD` del `.env` de la VM (no se guarda en el repositorio).

| Dato | Valor |
|---|---|
| Grupo de recursos | `rg-robos-leon` |
| VM | `vm-robos` |
| Sistema | Ubuntu 22.04 |
| Tamaño | `Standard_B2as_v2` |
| Región | `chilecentral` |
| Usuario de la VM | `azureuser` |
| Rama desplegada | `feat/entrega-2p` |
| Commit del override | `8a4cada` |

## Decisión de arquitectura

Se eligió una VM Linux con Docker que corre el mismo compose, por ser lo más fiel al stack existente. Azure Container Apps con PostgreSQL gestionado queda como alternativa si el profesor pide un servicio concreto.

Ruta de las peticiones: navegador → nginx (`web`, puerto 80) → FastAPI (`api`) → PostgreSQL (`db`).

## Archivo de producción: `docker-compose.azure.yml`

Override que se usa junto al compose base:

```bash
docker compose -f docker-compose.yml -f docker-compose.azure.yml up -d --build
```

Cambios respecto al compose de desarrollo:

- `api` y `db` sin puertos publicados.
- `web` publica `80:8080` (desde SC-015 nginx corre sin root y escucha en 8080 dentro del contenedor).
- `api` arranca sin `--reload` y sin montar `api/app` ni `api/alembic`.
- `ENTORNO=desarrollo` deja Swagger en `/api/docs` (SC-013 lo apagaría con `produccion`); se mantiene porque el examen pide la URL de la documentación.
- `restart: unless-stopped` en los tres servicios.
- `CORS_ORIGINS` se arma con `AZURE_VM_IP` del `.env`.

Se validó con `docker compose config` y variables de prueba.

## Variables del `.env` de la VM

El archivo se crea en la VM con secretos generados ahí (`openssl rand -hex`) y `chmod 600`. No se versiona.

| Variable | Notas |
|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Credenciales de la base |
| `APP_DB_PASSWORD` | Contraseña de `rol_aplicacion`, el usuario de la API sin DDL (SC-016); obligatoria |
| `JWT_SECRET` | Mínimo 32 caracteres (`openssl rand -hex 32`) |
| `PIPELINE_ML_PASSWORD` | 8 a 64 caracteres |
| `CLAUDE_LECTOR_PASSWORD` | Rol de solo lectura del MCP |
| `SEED_PASSWORD` | Mínimo 8 caracteres; contraseña de los 3 usuarios de ejemplo |
| `AZURE_VM_IP` | IP pública de la VM |

## Scripts

Los comandos de abajo están empaquetados en [`scripts/`](scripts/) (índice en [`README.md`](README.md)): `01_crear_vm.sh`, `02_desplegar_vm.sh`, `03_gobierno.sh` (Lector, etiquetas, presupuesto) y `04_actualizar_vm.sh`.

## Pasos realizados

1. Lectura del PDF y revisión de `docker-compose.yml` y los Dockerfiles.
2. Override de producción `docker-compose.azure.yml`.
3. Commit y push a `feat/entrega-2p`: solo `docker-compose.azure.yml` y `.gitignore`.
4. Creación de la VM desde Azure Cloud Shell.
5. Instalación de Docker en la VM (compose v5.8.0).
6. Clone del repositorio privado con un token de GitHub de solo lectura.
7. Creación del `.env` en la VM y `docker compose up`.
8. Verificación en el navegador.

## Comandos

Cloud Shell (portal.azure.com, ícono `>_`):

```bash
az group create -n rg-robos-leon -l chilecentral
az vm create -g rg-robos-leon -n vm-robos --image Ubuntu2204 --size Standard_B2as_v2 \
  --admin-username azureuser --generate-ssh-keys
az vm open-port -g rg-robos-leon -n vm-robos --port 80 --priority 900
az vm user update -g rg-robos-leon -n vm-robos -u azureuser --ssh-key-value ~/.ssh/id_rsa.pub
ssh azureuser@68.211.149.2
```

En la VM:

```bash
curl -fsSL https://get.docker.com | sudo sh && sudo usermod -aG docker $USER
git clone -b feat/entrega-2p https://github.com/valerialva/PredictorRobos_IML.git robos
cd robos
# crear .env (ver tabla de variables)
docker compose -f docker-compose.yml -f docker-compose.azure.yml up -d --build
docker compose logs -f api
docker compose ps
```

En el Mac (imágenes de seguridad pedidas por el profesor; solo descargadas, no ejecutadas):

```bash
docker pull ghcr.io/gitleaks/gitleaks:latest
docker pull semgrep/semgrep
docker pull aquasec/trivy
docker pull ghcr.io/zaproxy/zaproxy:stable
```

| Herramienta | Qué revisa |
|---|---|
| gitleaks | Secretos en el repositorio |
| semgrep | Código (SAST) |
| trivy | Vulnerabilidades en dependencias e imágenes |
| ZAP | La aplicación en ejecución (DAST); apuntarlo solo a la propia app |

## Dónde se ejecuta cada comando

| Comando | Dónde |
|---|---|
| `az ...` | Cloud Shell (`diana [ ~ ]$`) |
| `git add`, `commit`, `push`, `docker pull` | Terminal del Mac |
| `git clone`, `.env`, `docker compose ...` | La VM (`azureuser@vm-robos`) |

La llave SSH quedó en Cloud Shell, por eso el `ssh` a la VM se hace desde ahí. `az` no existe dentro de la VM.

## Problemas encontrados y soluciones

| Problema | Causa | Solución |
|---|---|---|
| `syntax error near '<'` | El marcador `<región ...>` se interpretó como redirección de bash | Usar una región real |
| `RequestDisallowedByAzure` en `mexicocentral` | La política de la suscripción solo permite ciertas regiones | Probar otras regiones |
| `SkuNotAvailable` en `canadacentral` y `brazilsouth` (B2s y B2ms) | Sin capacidad para la suscripción | Listar tamaños con `az vm list-skus` y usar `B2as_v2` en `chilecentral` |
| `ResourceNotFound` de la IP al final de `az vm create` | El CLI consultó la IP antes de que se registrara | La VM sí se creó; se comprobó con `az vm list -g rg-robos-leon -d -o table` |
| `Permission denied (publickey)` | Cloud Shell regeneró su llave | `az vm user update` con la llave actual |
| `Invalid username or token` al clonar | Repo privado; GitHub no acepta contraseña | Token fine-grained con *Contents: Read-only* sobre este repositorio |

## Verificación

- `http://68.211.149.2/` muestra el login.
- `http://68.211.149.2/api/health` responde OK.
- `docker compose ps` en la VM: tres servicios en running o healthy.
- `http://68.211.149.2:8000` y `:5433` no conectan desde fuera.

## Limitaciones y riesgos

- Sirve por HTTP, sin HTTPS: la contraseña y la sesión viajan sin cifrar.
- Los tres usuarios de ejemplo comparten contraseña y uno es administrador.
- El puerto 22 (SSH) quedó abierto a todo internet, que es el valor por defecto de `az vm create`. Se puede restringir a una IP.
- Los datos son los de ejemplo ya procesados: por colonia, sin calle ni datos personales.

## Costo y operación

- La VM cobra por hora mientras esté asignada, aunque nadie use la aplicación. Revisar *Cost Management*.
- Detener el cobro de cómputo conservando el disco:

```bash
az vm deallocate -g rg-robos-leon -n vm-robos
```

- Volver a encenderla:

```bash
az vm start -g rg-robos-leon -n vm-robos
```

  Los contenedores arrancan solos. Si la IP pública cambia, actualizar `AZURE_VM_IP` en `.env` y ejecutar `docker compose -f docker-compose.yml -f docker-compose.azure.yml up -d`.
- Borrar todo (irreversible):

```bash
az group delete -n rg-robos-leon --yes
```

## Pendientes

- Borrar el token de GitHub (Settings → Developer settings → Fine-grained tokens), si no se ha hecho.
- Ejecutar `scripts/03_gobierno.sh` (o hacerlo en el portal) y capturar: rol de Lector, etiquetas y presupuesto con alertas.
- Capturas del login, `/api/health`, `docker compose ps` y la prueba de `:8000` y `:5433` sin conexión.
- ZAP baseline contra `http://68.211.149.2` (solo pasivo) y `curl -I` guardados en `docs/evidencias/despues/`.
- Confirmar en la VM que SC-016 está aplicada (`APP_DB_PASSWORD` en `.env`; la API corre como `rol_aplicacion`).
