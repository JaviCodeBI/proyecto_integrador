"""
Demostración no interactiva de los 8 casos de uso (útil para las capturas de pantalla).
Trabaja sobre una base temporal (data/musica_demo.db) para no alterar la base principal.

    python main.py --demo
"""
from __future__ import annotations

from .base_datos import RAIZ, inicializar
from .busqueda import Consulta
from .servicio import ErrorApp, Reproductor

ANCHO = 110


def titulo(n: int, texto: str, tecnica: str) -> None:
    print("\n" + "═" * ANCHO)
    print(f" CASO DE USO {n} · {texto}   —   {tecnica}")
    print("═" * ANCHO)


def lista(canciones, limite=None) -> None:
    for c in canciones[:limite]:
        print("  ", c.ficha())
    if limite and len(canciones) > limite:
        print(f"   … y {len(canciones) - limite} más")


def main() -> None:
    con = inicializar(RAIZ / "data" / "musica_demo.db", reiniciar=True)
    r = Reproductor(con)
    u = r.iniciar_sesion("ana@demo.mx", "Ana2026!")
    print(f"Sesión iniciada: {u['nombre']} <{u['correo']}> · catálogo de {len(r.catalogo)} canciones (arreglo)")

    # 1 ---------------------------------------------------------------------
    titulo(1, "REGISTRAR CANCIONES", "arreglo + inserción en árbol binario + tabla pistas")
    nueva = r.registrar_cancion("Bohemian Rhapsody", "Queen", "Rock", "A Night at the Opera", 1975, 10,
                                "EMI", "Freddie Mercury", "Roy Thomas Baker", 355)
    print(f"  ✔ Registrada: id={nueva.id} · {nueva.corta()} · ruta={nueva.ruta}")
    print(f"  Catálogo ahora: {len(r.catalogo)} canciones · nodos en el árbol: {len(r.catalogo.arbol_titulos)}")
    try:
        r.registrar_cancion("bohemian rhapsody", "QUEEN", "Rock", "Otro", 1975)
    except ErrorApp as e:
        print(f"  ✘ Intento duplicado rechazado: {e}")

    # 2 ---------------------------------------------------------------------
    titulo(2, "BUSCAR CANCIONES", "búsqueda binaria (exacta) y árbol binario de búsqueda (prefijo)")
    res, pasos = r.buscar_titulo("smoke on the water")
    print(f"  Búsqueda binaria de 'smoke on the water': {pasos} comparaciones (búsqueda lineal: hasta {len(r.catalogo)})")
    lista(res)
    arbol = r.catalogo.arbol_titulos
    print(f"\n  Árbol binario: {len(arbol)} canciones, altura {arbol.altura()}. Títulos que empiezan con 'the':")
    lista(r.buscar_inicio("the"), 6)

    # 3 ---------------------------------------------------------------------
    titulo(3, "CREAR LISTAS DE REPRODUCCIÓN", "lista enlazada persistida en lista_pista")
    r.crear_lista("Clásicos de los 60")
    for t in ["Penny Lane", "Soul Man", "White Rabbit", "Mustang Sally"]:
        r.agregar_a_lista("Clásicos de los 60", r.buscar_titulo(t)[0][0].id)
    r.mover_en_lista("Clásicos de los 60", 4, 1)               # Mustang Sally al inicio
    print("  Lista 'Clásicos de los 60' (recorrido recursivo, tras mover la 4.ª al inicio):")
    r.listas["Clásicos de los 60"].recorrer_recursivo(lambda i, c: print(f"     {i}. {c.corta()}"))
    filas = con.execute("""SELECT lp.orden, p.nombre FROM lista_pista lp JOIN pistas p USING (id_pista)
                           JOIN listas_reproduccion l USING (id_lista) WHERE l.nombre = ? ORDER BY lp.orden""",
                        ("Clásicos de los 60",)).fetchall()
    print("  En la base de datos:", [f"{o}:{n}" for o, n in filas])

    # 4 ---------------------------------------------------------------------
    titulo(4, "REPRODUCIR CANCIONES", "cola de reproducción (FIFO)")
    print(f"  Se encolan {r.encolar_lista('Clásicos de los 60')} canciones de la lista y 1 suelta.")
    r.encolar(nueva.id)
    print("  Cola:", " → ".join(c.titulo for c in r.cola))
    for _ in range(3):
        c = r.siguiente()
        print(f"  ▶ Reproduciendo: {c.corta():<55} pendientes en cola: {len(r.cola)}")

    # 5 ---------------------------------------------------------------------
    titulo(5, "HISTORIAL DE REPRODUCCIÓN", "pila (LIFO)")
    r.reproducir_ahora(r.buscar_titulo("Clocks")[0][0].id)
    print("  Historial (cima = más reciente):")
    for i, c in enumerate(r.ver_historial(), 1):
        print(f"     {i}. {c.corta()}")
    print(f"  ⏮ Anterior → vuelve a: {r.anterior().corta()}")
    print(f"  Historial tras 'anterior': {[c.titulo for c in r.ver_historial()]}")

    # 6 ---------------------------------------------------------------------
    titulo(6, "FAVORITOS", "lista enlazada especial (es_favoritos = 1)")
    for t in ["Bitter Sweet Symphony", "Juicy", "Penny Lane"]:
        r.alternar_favorito(r.buscar_titulo(t)[0][0].id)
    print("  Favoritos de Ana:")
    lista(r.favoritos())
    quitada = r.buscar_titulo("Juicy")[0][0]
    r.alternar_favorito(quitada.id)
    print(f"  ♡ Se desmarca '{quitada.titulo}' → favoritos: {[c.titulo for c in r.favoritos()]}")

    # 7 ---------------------------------------------------------------------
    titulo(7, "ORDENAMIENTO DE CANCIONES", "Quicksort (mediana de tres, partición de tres vías)")
    print("  Top 5 por posición alcanzada (asc; en empate, más semanas en lista primero):")
    lista(r.ordenar("posicion"), 5)
    print("\n  Top 5 por semanas en lista (desc):")
    lista(r.ordenar("racha", descendente=True), 5)
    print("\n  Las 5 más antiguas por año:")
    lista(r.ordenar("anio"), 5)

    # 8 ---------------------------------------------------------------------
    titulo(8, "BÚSQUEDA EFICIENTE", "índice invertido + facetas + tolerancia a errores + top-k")
    consultas = [
        Consulta(texto="beatels love"),
        Consulta(texto="nirv"),
        Consulta(genero="soul", decada=1960, solo_numero_uno=True, orden="anio"),
        Consulta(texto="love", anio_desde=1960, anio_hasta=1979, posicion_max=10, limite=5),
    ]
    for q in consultas:
        res = r.busqueda_avanzada(q)
        filtros = {k: v for k, v in vars(q).items() if v not in (None, "", False) and k not in ("limite", "orden")}
        print(f"\n  Consulta {filtros}")
        if res.correcciones:
            print("   ¿Quisiste decir?", res.correcciones)
        print("   Plan:", " | ".join(res.plan))
        print(f"   {res.total} coincidencias en {res.tiempo_ms:.3f} ms")
        lista(res.canciones, 5)

    print("\n  Artista seguido:", r.seguir_artista("Queen"), "· seguidos:", r.artistas_seguidos())
    con.close()


if __name__ == "__main__":
    main()
