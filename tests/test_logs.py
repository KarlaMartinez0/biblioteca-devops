"""Pruebas de los logs: la aplicación debe registrar solicitudes, advertencias y errores."""
import json
import logging

import pytest

import app.app as modulo_app


@pytest.fixture
def capturar_logs(caplog):
    """Permite leer los logs del logger 'biblioteca' (que normalmente no se propaga)."""
    modulo_app.logger.propagate = True
    caplog.set_level(logging.INFO, logger="biblioteca")
    yield caplog
    modulo_app.logger.propagate = False


def test_cada_solicitud_queda_registrada_con_metodo_ruta_y_estado(cliente, capturar_logs):
    cliente.get("/")
    registro = [r for r in capturar_logs.records if r.getMessage().startswith("Solicitud")][-1]
    assert registro.levelno == logging.INFO
    assert registro.method == "GET"
    assert registro.path == "/"
    assert registro.status == 200
    assert registro.duration_ms >= 0


def test_ruta_inexistente_se_registra_como_advertencia(cliente, capturar_logs):
    cliente.get("/ruta-que-no-existe")
    registro = [r for r in capturar_logs.records if r.getMessage().startswith("Solicitud")][-1]
    assert registro.levelno == logging.WARNING
    assert registro.status == 404


def test_crear_libro_registra_un_evento_de_negocio(crear_libro, capturar_logs):
    crear_libro("Libro de Prueba", "Autor de Prueba")
    mensajes = [r.getMessage() for r in capturar_logs.records]
    assert any("Libro creado" in m and "Libro de Prueba" in m for m in mensajes)


def test_libro_invalido_registra_advertencia(cliente, capturar_logs):
    cliente.post("/nuevo", data={"titulo": "", "autor": "Autor"})
    advertencias = [r for r in capturar_logs.records if r.levelno == logging.WARNING]
    assert any("rechazado" in r.getMessage() for r in advertencias)


def test_error_en_la_base_de_datos_se_registra_con_traza_y_responde_500(
    cliente, capturar_logs, monkeypatch
):
    def conexion_rota():
        raise RuntimeError("base de datos caída")

    monkeypatch.setattr(modulo_app, "get_connection", conexion_rota)
    respuesta = cliente.get("/")

    assert respuesta.status_code == 500
    errores = [r for r in capturar_logs.records if r.levelno == logging.ERROR]
    assert any("Error no controlado" in r.getMessage() and r.exc_info for r in errores)


def test_los_logs_se_emiten_en_formato_json(capsys):
    """El manejador real escribe JSON válido en la salida estándar."""
    manejador = modulo_app.logger.handlers[0]
    registro = logging.LogRecord("biblioteca", logging.INFO, __file__, 1, "hola", (), None)
    linea = manejador.formatter.format(registro)
    assert json.loads(linea)["message"] == "hola"
