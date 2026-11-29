# Pruebas automatizadas y logs

## 1. Ejecutar las pruebas localmente

Desde la raíz del repositorio:

```bash
# 1. Crear y activar un entorno virtual (solo la primera vez)
python -m venv venv
venv\Scripts\activate          # Windows (PowerShell o CMD)
source venv/bin/activate       # macOS / Linux

# 2. Instalar dependencias
pip install -r app/requirements.txt

# 3. Ejecutar toda la suite
python -m pytest -v
```

No hace falta instalar ni levantar PostgreSQL: sin la variable `DB_HOST`, las pruebas usan
una base SQLite temporal que se crea y se borra automáticamente.

Para correrlas contra PostgreSQL real (igual que en GitHub Actions) se definen las variables
de conexión antes de ejecutar `pytest`:

```bash
# Ejemplo: PostgreSQL local en el puerto 5432 con una base vacía llamada biblioteca_test
export DB_HOST=localhost DB_NAME=biblioteca_test DB_USER=postgres DB_PASSWORD=postgres
python -m pytest -v
```

(En PowerShell: `$env:DB_HOST="localhost"`, y así con cada variable.) La tabla `libros` se crea sola si no existe.

### Qué verifica cada archivo

| Tipo | Archivo | Qué comprueba |
| --- | --- | --- |
| Unitarias | `tests/test_unit.py` | `validar_libro` (título/autor vacíos, solo espacios, nulos) y el formato JSON de los logs. Sin base de datos. |
| Integración | `tests/test_integration.py` | El CRUD completo (crear, consultar, modificar, eliminar) contra la base de datos real, leyendo la tabla para confirmar el cambio. |
| Regresión | `tests/test_regresion.py` | Comportamientos que ya funcionaban y no deben romperse: datos inválidos no se guardan, eliminar borra solo el libro indicado, la búsqueda ignora mayúsculas y acepta texto parcial, el filtro de disponibles excluye libros sin copias. |
| Logs | `tests/test_logs.py` | Que cada solicitud, advertencia y error queden registrados con método, ruta, código y traza. |

Cada prueba empieza con la tabla `libros` vacía (fixture `tabla_limpia` en `tests/conftest.py`), por lo que
no dependen entre sí ni del orden de ejecución.

## 2. Logs de la aplicación

La aplicación escribe **un JSON por línea** en la salida estándar. Ejemplo:

```json
{"timestamp": "2026-11-29T19:01:02.764+00:00", "level": "INFO", "logger": "biblioteca", "message": "Solicitud GET / -> 200", "method": "GET", "path": "/", "status": 200, "duration_ms": 8.78, "remote_addr": "172.18.0.1"}
```

| Campo | Significado |
| --- | --- |
| `timestamp` | Fecha y hora del evento (UTC, ISO 8601, con milisegundos) |
| `level` | Severidad: `INFO`, `WARNING` o `ERROR` |
| `message` | Descripción del evento |
| `method`, `path`, `status`, `duration_ms`, `remote_addr` | Solo en las solicitudes HTTP |
| `exception` | Traza completa, solo en errores |

### Qué se registra

| Evento | Nivel |
| --- | --- |
| Inicio del servicio (puerto y motor de base de datos) | `INFO` |
| Cierre del servicio (al recibir la señal de Docker) | `INFO` |
| Cada solicitud HTTP con estado 2xx o 3xx | `INFO` |
| Solicitudes con estado 4xx (por ejemplo, ruta inexistente) y datos de libro rechazados | `WARNING` |
| Libro creado, modificado o eliminado | `INFO` |
| Fallo de conexión a la base de datos, excepciones y respuestas 5xx | `ERROR` |

El nivel mínimo se cambia con la variable `LOG_LEVEL` (`DEBUG`, `INFO`, `WARNING`, `ERROR`).

### Cómo consultar los logs

```bash
# Todos los logs del servicio web
docker compose logs web

# Seguirlos en vivo (Ctrl + C para salir)
docker compose logs -f web

# Solo las últimas 20 líneas
docker compose logs --tail 20 web

# Filtrar por severidad
docker compose logs web | grep ERROR            # macOS / Linux / Git Bash
docker compose logs web | Select-String ERROR   # PowerShell

# Solo los eventos de los últimos 10 minutos
docker compose logs --since 10m web
```

### Cómo provocar y detectar un error

1. Detener la base de datos: `docker compose stop db`
2. Abrir http://localhost:8080 (la página responde "Error interno del servidor").
3. Consultar `docker compose logs web | grep ERROR`: aparece la línea
   "No se pudo conectar a PostgreSQL" y el "Error no controlado" con su traza.
4. Restablecer el servicio: `docker compose start db
