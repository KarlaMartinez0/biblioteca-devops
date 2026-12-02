import json
import logging
import os
import signal
import sqlite3
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone

os.environ["PGCLIENTENCODING"] = "UTF8"

import psycopg2
import psycopg2.extras
from flask import Flask, abort, g, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException
from prometheus_client import Counter, Histogram, generate_latest

app = Flask(__name__)

# =====================================================================
# MÉTRICAS PROMETHEUS
# =====================================================================

REQUEST_COUNT = Counter(
    "biblioteca_requests_total",
    "Total de solicitudes recibidas"
)

REQUEST_TIME = Histogram(
    "biblioteca_request_duration_seconds",
    "Tiempo de respuesta de las solicitudes"
)

# =====================================================================
# 1. LOGS ESTRUCTURADOS (un JSON por línea, salida estándar)
# =====================================================================
class JsonFormatter(logging.Formatter):
    """Convierte cada registro de log en una línea JSON con fecha, nivel y mensaje."""

    CAMPOS_EXTRA = ("method", "path", "status", "duration_ms", "remote_addr")

    def format(self, record):
        datos = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc)
            .isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for campo in self.CAMPOS_EXTRA:
            if hasattr(record, campo):
                datos[campo] = getattr(record, campo)
        if record.exc_info:
            datos["exception"] = self.formatException(record.exc_info)
        return json.dumps(datos, ensure_ascii=False)


def configurar_logging():
    """Configura el logger 'biblioteca'. El nivel se cambia con la variable LOG_LEVEL."""
    manejador = logging.StreamHandler(sys.stdout)
    manejador.setFormatter(JsonFormatter())

    log = logging.getLogger("biblioteca")
    log.handlers = [manejador]
    log.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    log.propagate = False

    # Los logs de acceso de Werkzeug usan otro formato; los reemplazan los nuestros.
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    return log


logger = configurar_logging()


@app.before_request
def marcar_inicio_de_solicitud():
    g.inicio = time.perf_counter()


@app.after_request
def registrar_solicitud(respuesta):
    """Registra cada solicitud: método, ruta, código de respuesta y duración."""
    duracion_ms = round((time.perf_counter() - g.get("inicio", time.perf_counter())) * 1000, 2)
    REQUEST_COUNT.inc()
    REQUEST_TIME.observe(duracion_ms / 1000)
    if respuesta.status_code >= 500:
        nivel = logging.ERROR
    elif respuesta.status_code >= 400:
        nivel = logging.WARNING
    else:
        nivel = logging.INFO
    logger.log(
        nivel,
        "Solicitud %s %s -> %s",
        request.method, request.path, respuesta.status_code,
        extra={
            "method": request.method,
            "path": request.path,
            "status": respuesta.status_code,
            "duration_ms": duracion_ms,
            "remote_addr": request.remote_addr,
        },
    )
    return respuesta


@app.errorhandler(Exception)
def registrar_error_no_controlado(error):
    """Registra con traza completa cualquier excepción inesperada y responde 500."""
    if isinstance(error, HTTPException):  # 404, 405... se tratan como siempre
        return error
    logger.exception("Error no controlado en %s %s", request.method, request.path)
    return "Error interno del servidor", 500


# =====================================================================
# 2. ACCESO A LA BASE DE DATOS
# =====================================================================
def usar_sqlite():
    """SQLite solo se usa si se pide explícitamente con DB_ENGINE=sqlite (pruebas/desarrollo)."""
    return os.environ.get("DB_ENGINE", "postgres").lower() == "sqlite"


def conexion_sqlite():
    conn = sqlite3.connect(os.environ.get("SQLITE_PATH", "biblioteca_local.db"))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS libros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            autor TEXT NOT NULL,
            genero TEXT,
            anio INTEGER,
            copias INTEGER DEFAULT 1
        );
        """
    )
    conn.commit()
    return conn


def get_connection():
    """Conexión a PostgreSQL con variables de entorno (o SQLite si DB_ENGINE=sqlite)."""
    if usar_sqlite():
        return conexion_sqlite()

    host = os.environ.get("DB_HOST", "localhost")
    nombre = os.environ.get("DB_NAME", "biblioteca")
    try:
        return psycopg2.connect(
            host=host,
            dbname=nombre,
            user=os.environ.get("DB_USER", "postgres"),
            password=os.environ.get("DB_PASSWORD", "postgres"),
            cursor_factory=psycopg2.extras.RealDictCursor,
            client_encoding="UTF8",
        )
    except psycopg2.OperationalError:
        logger.error("No se pudo conectar a PostgreSQL (host=%s, base=%s)", host, nombre)
        raise


@contextmanager
def conexion():
    """Abre una conexión y garantiza que se cierre, aunque ocurra un error."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def adaptar(conn, consulta):
    """Las consultas se escriben con %s (PostgreSQL); para SQLite se convierten a ?."""
    if isinstance(conn, sqlite3.Connection):
        return consulta.replace("%s", "?").replace("ILIKE", "LIKE")
    return consulta


def consultar(consulta, parametros=()):
    """Ejecuta un SELECT y devuelve todas las filas."""
    with conexion() as conn:
        cur = conn.cursor()
        cur.execute(adaptar(conn, consulta), parametros)
        filas = cur.fetchall()
        cur.close()
    return filas


def consultar_uno(consulta, parametros=()):
    """Ejecuta un SELECT y devuelve una sola fila (o None)."""
    with conexion() as conn:
        cur = conn.cursor()
        cur.execute(adaptar(conn, consulta), parametros)
        fila = cur.fetchone()
        cur.close()
    return fila


def modificar(consulta, parametros=()):
    """Ejecuta un INSERT, UPDATE o DELETE y confirma el cambio."""
    with conexion() as conn:
        cur = conn.cursor()
        cur.execute(adaptar(conn, consulta), parametros)
        conn.commit()
        cur.close()


# =====================================================================
# 3. LÓGICA DE NEGOCIO
# =====================================================================
def validar_libro(titulo, autor):
    """Valida los datos obligatorios de un libro. Retorna (es_valido, mensaje_error)."""
    if not titulo or not titulo.strip():
        return False, "El título no puede estar vacío"
    if not autor or not autor.strip():
        return False, "El autor no puede estar vacío"
    return True, ""


def leer_formulario():
    """Extrae del formulario los datos de un libro."""
    return {
        "titulo": request.form.get("titulo", ""),
        "autor": request.form.get("autor", ""),
        "genero": request.form.get("genero", ""),
        "anio": request.form.get("anio") or None,
        "copias": request.form.get("copias") or 1,
    }


# =====================================================================
# 4. RUTAS (CRUD + funcionalidades nuevas)
# =====================================================================
@app.route("/")
def index():
    """Consultar: lista todos los libros."""
    libros = consultar("SELECT * FROM libros ORDER BY id;")
    return render_template("index.html", libros=libros)


@app.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    """Crear un nuevo registro."""
    if request.method == "POST":
        datos = leer_formulario()
        valido, mensaje = validar_libro(datos["titulo"], datos["autor"])
        if not valido:
            logger.warning("Libro rechazado al crear: %s", mensaje)
            return render_template("form.html", libro=None, error=mensaje)

        modificar(
            "INSERT INTO libros (titulo, autor, genero, anio, copias) "
            "VALUES (%s, %s, %s, %s, %s);",
            (datos["titulo"], datos["autor"], datos["genero"], datos["anio"], datos["copias"]),
        )
        logger.info("Libro creado: '%s' de %s", datos["titulo"], datos["autor"])
        return redirect(url_for("index"))

    return render_template("form.html", libro=None)


@app.route("/editar/<int:libro_id>", methods=["GET", "POST"])
def editar(libro_id):
    """Modificar un registro existente."""
    if request.method == "POST":
        datos = leer_formulario()
        valido, mensaje = validar_libro(datos["titulo"], datos["autor"])
        if not valido:
            logger.warning("Libro %s rechazado al editar: %s", libro_id, mensaje)
            return render_template("form.html", libro=datos, error=mensaje)

        modificar(
            "UPDATE libros SET titulo=%s, autor=%s, genero=%s, anio=%s, copias=%s "
            "WHERE id=%s;",
            (datos["titulo"], datos["autor"], datos["genero"], datos["anio"],
             datos["copias"], libro_id),
        )
        logger.info("Libro %s modificado", libro_id)
        return redirect(url_for("index"))

    libro = consultar_uno("SELECT * FROM libros WHERE id=%s;", (libro_id,))
    if libro is None:
        abort(404)
    return render_template("form.html", libro=libro)


@app.route("/eliminar/<int:libro_id>", methods=["POST"])
def eliminar(libro_id):
    """Eliminar un registro."""
    modificar("DELETE FROM libros WHERE id=%s;", (libro_id,))
    logger.info("Libro %s eliminado", libro_id)
    return redirect(url_for("index"))


@app.route("/buscar")
def buscar_por_autor():
    """Funcionalidad nueva 1: búsqueda de libros por autor (sin distinguir mayúsculas)."""
    autor = request.args.get("autor", "")
    libros = consultar(
        "SELECT * FROM libros WHERE autor ILIKE %s ORDER BY id;", (f"%{autor}%",)
    )
    return render_template("index.html", libros=libros, filtro_autor=autor)


@app.route("/disponibles")
def disponibles():
    """Funcionalidad nueva 2: filtro de libros con copias disponibles."""
    libros = consultar("SELECT * FROM libros WHERE copias > 0 ORDER BY id;")
    return render_template("index.html", libros=libros, filtro_disponibles=True)

@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {
        "Content-Type": "text/plain; charset=utf-8"
    }

# =====================================================================
# 5. ARRANQUE Y CIERRE DEL SERVICIO
# =====================================================================
def al_recibir_senal(signum, frame):
    """Docker envía SIGTERM al detener el contenedor: se registra y se cierra ordenadamente."""
    logger.info("Señal %s recibida: cerrando el servicio", signal.Signals(signum).name)
    sys.exit(0)

        
if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    # El modo debug de Flask permite ejecutar código desde el navegador: solo se activa si se pide.
    depurar = os.environ.get("FLASK_DEBUG", "0") == "1"

    signal.signal(signal.SIGTERM, al_recibir_senal)
    logger.info(
        "Servicio iniciado en el puerto %s (motor de base de datos: %s)",
        puerto, "sqlite" if usar_sqlite() else "postgres",
    )
    try:
        app.run(host="0.0.0.0", port=puerto, debug=depurar)
    finally:
        logger.info("Servicio detenido")
