"""Pruebas automáticas:  python -m pytest -q"""
import random
import sqlite3
import sys
from pathlib import Path

import pytest  # type: ignore[import-not-found]

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reproductor.algoritmos import busqueda_binaria, distancia_edicion, normalizar, quicksort, rango_prefijo
from reproductor.base_datos import inicializar
from reproductor.busqueda import Consulta
from reproductor.estructuras import ArbolBinarioBusqueda, Cola, ListaEnlazada, Pila
from reproductor.servicio import ErrorApp, Reproductor


# ------------------------------------------------------------ estructuras
def test_pila_lifo_y_capacidad():
    p = Pila(capacidad=3)
    for x in range(5):
        p.apilar(x)
    assert list(p) == [4, 3, 2] and len(p) == 3
    assert p.desapilar() == 4 and p.cima() == 3


def test_cola_fifo():
    c = Cola()
    for x in "abc":
        c.encolar(x)
    assert [c.desencolar() for _ in range(3)] == list("abc")
    assert c.esta_vacia()
    with pytest.raises(IndexError):
        c.desencolar()


def test_lista_enlazada_operaciones():
    le = ListaEnlazada()
    for x in [1, 2, 3, 4]:
        le.agregar(x)
    le.insertar(0, 0)
    le.eliminar(lambda v: v == 2)
    le.mover(3, 0)                      # el último (4) al inicio
    assert list(le) == [4, 0, 1, 3]
    le.eliminar(lambda v: v == 3)       # eliminar la cola actualiza el puntero final
    le.agregar(9)
    assert list(le) == [4, 0, 1, 9]
    visitados = []
    le.recorrer_recursivo(lambda i, v: visitados.append((i, v)))
    assert visitados[0] == (1, 4) and len(visitados) == 4


def test_arbol_busqueda_y_prefijo():
    claves = sorted(f"t{i:03d}" for i in range(100))
    arbol = ArbolBinarioBusqueda.desde_ordenados([(k, k) for k in claves])
    assert arbol.altura() == 7                       # ⌈log2(101)⌉
    assert arbol.buscar("t050") == ["t050"] and arbol.buscar("x") == []
    assert arbol.inorden() == claves
    assert arbol.buscar_prefijo("t01") == [f"t01{i}" for i in range(10)]
    arbol.insertar("t050", "repetido")
    assert arbol.buscar("t050") == ["t050", "repetido"]


# ------------------------------------------------------------ algoritmos
@pytest.mark.parametrize("n", [0, 1, 2, 10, 500])
def test_quicksort_igual_a_sorted(n):
    datos = [random.randint(0, 20) for _ in range(n)]
    assert quicksort(datos) == sorted(datos)
    assert quicksort(datos, descendente=True) == sorted(datos, reverse=True)


def test_busqueda_binaria():
    datos = list(range(0, 200, 2))
    i, pasos = busqueda_binaria(datos, 88)
    assert datos[i] == 88 and pasos <= 7
    assert busqueda_binaria(datos, 89)[0] == -1
    assert rango_prefijo(["ab", "abc", "abd", "b"], "ab") == ["ab", "abc", "abd"]


def test_normalizar_y_distancia():
    assert normalizar("Can’t Help — Fallin'") == "cant help fallin"
    assert distancia_edicion("beatels", "beatles") == 2
    assert distancia_edicion("nirvan", "nirvana") == 1


# ------------------------------------------------------------ aplicación
@pytest.fixture
def r(tmp_path):
    con = inicializar(tmp_path / "prueba.db")
    rep = Reproductor(con)
    rep.iniciar_sesion("javi@demo.mx", "Javi2026!")
    yield rep
    con.close()


def test_catalogo_cargado(r):
    assert len(r.catalogo) == 150
    tablas = {t: r.con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("artistas", "albumes", "pistas", "usuarios")}
    assert tablas == {"artistas": 125, "albumes": 140, "pistas": 150, "usuarios": 3}


def test_integridad_referencial(r):
    with pytest.raises(sqlite3.IntegrityError):
        r.con.execute("INSERT INTO pistas (id_album, nombre, ruta, estado_lista) VALUES (9999, 'x', 'x', 'x')")


def test_login_incorrecto(r):
    with pytest.raises(ErrorApp):
        r.iniciar_sesion("javi@demo.mx", "mala")


def test_cu1_registrar_y_duplicado(r):
    c = r.registrar_cancion("Nueva Canción", "Artista Nuevo", "Pop", "Álbum X", 2024)
    assert r.buscar_titulo("nueva cancion")[0][0].id == c.id
    assert r.busqueda_avanzada(Consulta("artista nuevo")).canciones[0].id == c.id
    with pytest.raises(ErrorApp):
        r.registrar_cancion("NUEVA CANCIÓN", "artista nuevo", "Pop", "Y", 2024)


def test_cu2_buscar(r):
    res, pasos = r.buscar_titulo("PENNY LANE")
    assert res[0].artista == "The Beatles" and pasos <= 8
    assert {c.titulo for c in r.buscar_inicio("sweet")} == {
        "Sweet Dreams (Are Made of This)", "Sweet Emotion", "Sweet Home Alabama"}


def test_cu3_cu6_listas_y_favoritos_persisten(r, tmp_path):
    r.crear_lista("Mi lista")
    ids = [c.id for c in r.catalogo.canciones[:3]]
    for i in ids:
        r.agregar_a_lista("Mi lista", i)
    r.mover_en_lista("Mi lista", 3, 1)
    r.alternar_favorito(ids[0])
    with pytest.raises(ErrorApp):
        r.agregar_a_lista("Mi lista", ids[0])
    otro = Reproductor(r.con)                       # nueva sesión: se recarga desde la BD
    otro.iniciar_sesion("javi@demo.mx", "Javi2026!")
    assert [c.id for c in otro.listas["Mi lista"]] == [ids[2], ids[0], ids[1]]
    assert [c.id for c in otro.favoritos()] == [ids[0]]
    with pytest.raises(ErrorApp):
        otro.eliminar_lista("Favoritos")


def test_cu4_cu5_cola_e_historial(r):
    a, b, c = r.catalogo.canciones[:3]
    for x in (a, b, c):
        r.encolar(x.id)
    assert r.siguiente() is a and r.siguiente() is b
    assert r.ver_historial() == [b, a]
    assert r.anterior() is a and r.actual is a


def test_cu7_ordenar(r):
    por_racha = r.ordenar("racha", descendente=True)
    assert [c.racha for c in por_racha] == sorted((c.racha for c in por_racha), reverse=True)
    por_pos = r.ordenar("posicion")
    posiciones = [c.posicion for c in por_pos if c.posicion]
    assert posiciones == sorted(posiciones) and por_pos[-1].posicion is None
    with pytest.raises(ErrorApp):
        r.ordenar("inexistente")


def test_cu8_busqueda_avanzada(r):
    res = r.busqueda_avanzada(Consulta("beatels love"))
    assert res.correcciones == {"beatels": "beatles"}
    assert res.canciones[0].titulo == "All You Need Is Love"
    res = r.busqueda_avanzada(Consulta(genero="hip-hop", decada=1990))
    assert res.total > 0 and all(c.genero == "Hip-Hop" and 1990 <= c.anio < 2000 for c in res.canciones)
    res = r.busqueda_avanzada(Consulta(anio_desde=1960, anio_hasta=1969, solo_numero_uno=True, limite=100))
    assert all(c.posicion == 1 and 1960 <= c.anio <= 1969 for c in res.canciones)
