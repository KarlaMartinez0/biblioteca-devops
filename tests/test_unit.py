"""Pruebas unitarias: funciones aisladas, sin base de datos ni servidor."""
import json
import logging

from app.app import JsonFormatter, adaptar, validar_libro


# ---------- validar_libro ----------
def test_validar_libro_con_titulo_vacio_es_invalido():
    valido, mensaje = validar_libro("", "Gabriel García Márquez")
    assert valido is False
    assert "título" in mensaje.lower()


def test_validar_libro_con_autor_vacio_es_invalido():
    valido, mensaje = validar_libro("Cien años de soledad", "")
    assert valido is False
    assert "autor" in mensaje.lower()


def test_validar_libro_con_datos_completos_es_valido():
    valido, mensaje = validar_libro("Cien años de soledad", "Gabriel García Márquez")
    assert valido is True
    assert mensaje == ""


def test_validar_libro_rechaza_titulo_con_solo_espacios():
    valido, _ = validar_libro("     ", "Autor")
    assert valido is False


def test_validar_libro_rechaza_autor_con_solo_espacios():
    valido, _ = validar_libro("Título", "   ")
    assert valido is False


def test_validar_libro_rechaza_valores_nulos():
    assert validar_libro(None, "Autor")[0] is False
    assert validar_libro("Título", None)[0] is False


# ---------- adaptar consultas entre PostgreSQL y SQLite ----------
def test_adaptar_no_cambia_la_consulta_para_postgres():
    consulta = "SELECT * FROM libros WHERE autor ILIKE %s;"
    assert adaptar(object(), consulta) == consulta


# ---------- formato de los logs ----------
def test_json_formatter_genera_json_con_fecha_nivel_y_mensaje():
    registro = logging.LogRecord(
        name="biblioteca", level=logging.WARNING, pathname=__file__, lineno=1,
        msg="Mensaje de %s", args=("prueba",), exc_info=None,
    )
    salida = json.loads(JsonFormatter().format(registro))
    assert salida["level"] == "WARNING"
    assert salida["message"] == "Mensaje de prueba"
    assert "timestamp" in salida and salida["timestamp"].endswith("+00:00")


def test_json_formatter_incluye_campos_extra_de_la_solicitud():
    registro = logging.LogRecord(
        name="biblioteca", level=logging.INFO, pathname=__file__, lineno=1,
        msg="Solicitud", args=(), exc_info=None,
    )
    registro.method = "GET"
    registro.status = 200
    salida = json.loads(JsonFormatter().format(registro))
    assert salida["method"] == "GET"
    assert salida["status"] == 200
