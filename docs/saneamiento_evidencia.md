# SC-007 · Evidencia de saneamiento

Una sección por capa: comando, resultado **antes** (pruebas en rojo), resultado **después** (verde, contra el stack real) y commit.

Fecha de inicio: 2026-11-03 · Rama: `feat/sc-007-saneamiento` (desde `feat/sc-005-riesgo-real`).

## Capa 1 · Arranque (R9)

**Causa confirmada (antes era «sin confirmar»):** `docker compose up -d --build web` también reconstruye las dependencias (`api`) y Compose 5.0.1 **recrea** el contenedor `api` aunque la imagen y el hash de configuración no cambien (`docker events`: `api create/kill/stop/die/destroy/rename/start`). `up -d --force-recreate web` (sin `--build`) y `up -d --build --no-deps web` dejan `api` intacta.

**Prueba:** `scripts/prueba_arranque.sh` (nueva). Mide si `api` se reinicia y cuántos segundos `/api/health` no da 200.

| Comando | Antes (rojo) | Después (verde) |
|---|---|---|
| `up -d --build web` | `FALLA api se reinició`; `/api/health` sin 200 durante 3 s (2 corridas) | `FALLA api se reinició` (sigue), pero `/api/health` sin 200 durante 1 s por el `healthcheck` |
| `up -d --build --no-deps web` | — | `ok api no se reinició`; sin 200 durante 1 s |

**Cambios:** `healthcheck` en `api` (`/health`, `start_period` 20 s por `alembic upgrade head`); `web` con `depends_on: api: service_healthy`; el comando documentado en `CLAUDE.md` pasa a `--no-deps`.

**Límite:** Compose sigue recreando `api` si se omite `--no-deps`; se resuelve por convención documentada, no por configuración.
