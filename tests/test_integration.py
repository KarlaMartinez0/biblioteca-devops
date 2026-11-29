"""Pruebas de integración: rutas de Flask + base de datos real (CRUD completo)."""


def test_cargar_pagina_principal(cliente):
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200


def test_formulario_nuevo_libro_carga(cliente):
    respuesta = cliente.get("/nuevo")
    assert respuesta.status_code == 200


def test_crear_libro_lo_guarda_en_la_base_de_datos(crear_libro, listar_libros):
    respuesta = crear_libro("El Quijote", "Miguel de Cervantes", copias="3")
    assert respuesta.status_code == 302  # redirige al listado
    libros = listar_libros()
    assert len(libros) == 1
    assert libros[0]["titulo"] == "El Quijote"
    assert libros[0]["copias"] == 3


def test_libro_creado_aparece_en_el_listado(cliente, crear_libro):
    crear_libro("Rayuela", "Julio Cortázar")
    respuesta = cliente.get("/")
    assert "Rayuela".encode() in respuesta.data


def test_modificar_libro_actualiza_los_datos(cliente, crear_libro, listar_libros):
    crear_libro("Titulo Original", "Autor A", copias="1")
    libro_id = listar_libros()[0]["id"]

    respuesta = cliente.post(
        f"/editar/{libro_id}",
        data={"titulo": "Titulo Nuevo", "autor": "Autor A", "genero": "Ensayo",
              "anio": "2020", "copias": "7"},
    )
    assert respuesta.status_code == 302
    libro = listar_libros()[0]
    assert libro["titulo"] == "Titulo Nuevo"
    assert libro["copias"] == 7


def test_eliminar_libro_lo_quita_de_la_base_de_datos(cliente, crear_libro, listar_libros):
    crear_libro("Libro a Borrar", "Autor B")
    libro_id = listar_libros()[0]["id"]

    respuesta = cliente.post(f"/eliminar/{libro_id}")
    assert respuesta.status_code == 302
    assert listar_libros() == []


def test_editar_libro_inexistente_responde_404(cliente):
    assert cliente.get("/editar/999999").status_code == 404


def test_busqueda_por_autor_devuelve_solo_coincidencias(cliente, crear_libro):
    crear_libro("1984", "George Orwell")
    crear_libro("Rayuela", "Julio Cortazar")
    respuesta = cliente.get("/buscar?autor=Orwell")
    assert b"1984" in respuesta.data
    assert b"Rayuela" not in respuesta.data


def test_filtro_disponibles_funciona(cliente):
    assert cliente.get("/disponibles").status_code == 200
