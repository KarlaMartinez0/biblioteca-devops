"""Configuración compartida de las pruebas.

Motor de base de datos:
  * En GitHub Actions (variable DB_HOST definida) se usa PostgreSQL real.
  * En el computador del desarrollador (sin DB_HOST) se usa un SQLite temporal,
    así que las pruebas corren sin instalar ni levantar nada más.
  * Se puede forzar cualquiera de los dos con DB_ENGINE=postgres o DB_ENGINE=sqlite.
"""
import os

if "DB_ENGINE" not in os.environ:
    os.environ["DB_ENGINE"] = "postgres" if os.environ.get("DB_HOST") else "sqlite"

import pytest

from app.app import app as flask_app
from app.app import get_connection, usar_sqlite


@pytest.fixture(scope="session", autouse=True)
def preparar_base_de_datos(tmp_path_factory):
    """Deja lista la base de datos de pruebas (tabla 'libros')."""
    if usar_sqlite():
        # Archivo temporal, se borra solo al terminar. Nunca toca datos reales.
        os.environ["SQLITE_PATH"] = str(tmp_path_factory.mktemp("bd") / "pruebas.db")
    else:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS libros (
                id SERIAL PRIMARY KEY,
                titulo VARCHAR(150) NOT NULL,
                autor VARCHAR(100) NOT NULL,
                genero VARCHAR(50),
                anio INT,
                copias INT DEFAULT 1
            );
            """
        )
        conn.commit()
        cur.close()
        conn.close()
    yield


@pytest.fixture(autouse=True)
def tabla_limpia():
    """Cada prueba empieza con la tabla vacía, para que no dependan entre sí."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM libros;")
    conn.commit()
    cur.close()
    conn.close()
    yield


@pytest.fixture
def cliente():
    """Cliente HTTP de prueba de Flask (simula un navegador)."""
    flask_app.config["TESTING"] = True
    return flask_app.test_client()


@pytest.fixture
def listar_libros():
    """Devuelve una función que lee directamente la tabla 'libros' de la base de datos."""

    def _listar():
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM libros ORDER BY id;")
        filas = [dict(fila) for fila in cur.fetchall()]
        cur.close()
        conn.close()
        return filas

    return _listar


@pytest.fixture
def crear_libro(cliente):
    """Devuelve una función que crea un libro usando el formulario real de la aplicación."""

    def _crear(titulo, autor, genero="Novela", anio="2000", copias="1"):
        return cliente.post(
            "/nuevo",
            data={"titulo": titulo, "autor": autor, "genero": genero,
                  "anio": anio, "copias": copias},
        )

    return _crear
