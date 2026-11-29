"""Pruebas de regresión: protegen comportamientos que YA funcionaban y no deben romperse.

Si en el futuro alguien cambia el código y alguna de estas pruebas falla, significa que
rompió algo que antes funcionaba (de ahí el nombre "regresión").
"""
import pytest


def test_regresion_libro_con_titulo_vacio_no_se_guarda(cliente, listar_libros):
    respuesta = cliente.post("/nuevo", data={"titulo": "   ", "autor": "Autor"})
    assert respuesta.status_code == 200  # vuelve al formulario, no redirige
    assert "El título no puede estar vacío".encode() in respuesta.data
    assert listar_libros() == []


def test_regresion_editar_con_datos_invalidos_no_modifica_el_libro(
    cliente, crear_libro, listar_libros
):
    crear_libro("Libro Intacto", "Autor Original")
    libro_id = listar_libros()[0]["id"]

    cliente.post(f"/editar/{libro_id}", data={"titulo": "", "autor": "Otro"})
    libro = listar_libros()[0]
    assert libro["titulo"] == "Libro Intacto"
    assert libro["autor"] == "Autor Original"


def test_regresion_eliminar_solo_borra_el_libro_indicado(cliente, crear_libro, listar_libros):
    crear_libro("Libro 1", "Autor")
    crear_libro("Libro 2", "Autor")
    primer_id = listar_libros()[0]["id"]

    cliente.post(f"/eliminar/{primer_id}")
    restantes = listar_libros()
    assert len(restantes) == 1
    assert restantes[0]["titulo"] == "Libro 2"


def test_regresion_busqueda_por_autor_no_distingue_mayusculas(cliente, crear_libro):
    crear_libro("1984", "George Orwell")
    respuesta = cliente.get("/buscar?autor=oRWELL")
    assert b"1984" in respuesta.data


def test_regresion_busqueda_por_autor_acepta_texto_parcial(cliente, crear_libro):
    crear_libro("1984", "George Orwell")
    respuesta = cliente.get("/buscar?autor=Geor")
    assert b"1984" in respuesta.data


def test_regresion_busqueda_vacia_devuelve_todos_los_libros(cliente, crear_libro):
    crear_libro("Libro 1", "Autor Uno")
    crear_libro("Libro 2", "Autor Dos")
    respuesta = cliente.get("/buscar?autor=")
    assert b"Libro 1" in respuesta.data and b"Libro 2" in respuesta.data


def test_regresion_filtro_disponibles_excluye_libros_sin_copias(cliente, crear_libro):
    crear_libro("Libro Disponible", "Autor", copias="2")
    crear_libro("Libro Agotado", "Autor", copias="0")
    respuesta = cliente.get("/disponibles")
    assert b"Libro Disponible" in respuesta.data
    assert b"Libro Agotado" not in respuesta.data


@pytest.mark.parametrize("ruta", ["/", "/nuevo", "/buscar?autor=x", "/disponibles"])
def test_regresion_las_rutas_principales_responden_200(cliente, ruta):
    assert cliente.get(ruta).status_code == 200
