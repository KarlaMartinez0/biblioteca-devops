# Biblioteca DevOps

Aplicación web de gestión de biblioteca desarrollada con **Flask** y **PostgreSQL**, orquestada mediante **Docker Compose** e integrada con observabilidad (**logs estructurados en JSON**, **Prometheus** y **Grafana**), pruebas automatizadas e integración/entrega continua (CI/CD).

## Arquitectura del Sistema

El entorno se compone de los siguientes servicios conectados en red dentro de Docker Compose:

- **Aplicación web (`app_biblioteca` / `web`):** Servicio en Python (Flask) para gestionar libros (crear, consultar, buscar por autor, editar, eliminar y filtrar disponibles), exponer métricas en `/metrics` y emitir logs estructurados en formato JSON por salida estándar (`stdout`).
- **Base de datos (`postgres_biblioteca` / `db`):** Instancia de PostgreSQL con persistencia en volumen (`biblioteca-devops_pgdata`) y verificación de salud (`healthcheck`).
- **Recolector de métricas (`prometheus_biblioteca` / `prometheus`):** Raspa periódicamente `/metrics` del servicio web (`job="biblioteca"`, `instance="web:5000"`) para almacenar series temporales.
- **Visualización (`grafana_biblioteca` / `grafana`):** Conectado a Prometheus para consultar y graficar métricas de tráfico y comportamiento del sistema en tiempo real.

## Requisitos Previos

- Docker y Docker Compose instalados y en ejecución.
- Git (para clonar el repositorio y gestionar cambios).

## Ejecución Rápida con Docker Compose

1. Clona el repositorio y entra en la carpeta del proyecto:
   git clone https://github.com/KarlaMartinez0/biblioteca-devops.git
   cd biblioteca-devops

2. Levanta todos los servicios:
   docker compose up -d --build

3. Verifica el estado de los contenedores:
   docker compose ps

### Puertos y Accesos Locales

- **Aplicación Web (Biblioteca):** `http://localhost:8081`
- **Endpoint de Métricas (Flask):** `http://localhost:8080/metrics`
- **Prometheus:** `http://localhost:9090`
- **Grafana:** `http://localhost:3000`

## Observabilidad (Logs JSON, Prometheus y Grafana)

### 1. Logs Estructurados en JSON
La aplicación emite logs en formato JSON con campos clave como `timestamp`, `level`, `logger`, `message`, `method`, `path`, `status`, `duration_ms` y `remote_addr`.

Para inspeccionar los logs en tiempo real:
docker compose logs --tail=30 web

### 2. Prometheus
- Abre `http://localhost:9090` y dirígete a **Status -> Target health**.
- Verifica que el job `biblioteca` (`http://web:5000/metrics`) aparezca en estado **UP**.

### 3. Grafana
- Ingresa a `http://localhost:3000` (credenciales por defecto: `admin` / `admin`).
- Configura el *data source* de Prometheus apuntando a `http://prometheus:9090`.
- En el dashboard **Biblioteca DevOps - Observabilidad**, consulta métricas como `biblioteca_requests_total` para visualizar el volumen de solicitudes en tiempo real.

## Pruebas Automatizadas

Para ejecutar la suite de pruebas del proyecto:
pytest

## Evidencias

### Interfaz de la aplicación
![Interfaz web de Gestión de Biblioteca](evidencias/app-biblioteca.png)

### Logs estructurados en JSON
![Logs JSON en PowerShell con creación de libro y peticiones HTTP](evidencias/logs-json-libro.png)

### Target de Prometheus en estado UP
![Prometheus mostrando el job biblioteca en UP](evidencias/prometheus-up.png)

### Dashboard de Grafana
![Dashboard Biblioteca DevOps - Observabilidad graficando biblioteca_requests_total](evidencias/grafana-dashboard.png)
