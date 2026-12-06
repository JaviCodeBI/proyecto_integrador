"""
Interfaz de consola. Los menús se recorren de forma RECURSIVA: cada opción termina
volviendo a llamar al mismo menú (caso recursivo) y la opción "0" es el caso base.

Ejecutar desde la carpeta del proyecto:   python -m reproductor.app   (con PYTHONPATH=src)
o simplemente:                             python main.py
"""
from __future__ import annotations

from .base_datos import USUARIOS_DEMO, inicializar
from .busqueda import Consulta
from .catalogo import CAMPOS_ORDEN, Cancion
from .servicio import NOMBRE_FAVORITOS, ErrorApp, Reproductor

LINEA = "─" * 110


# ---------------------------------------------------------------- utilidades
def pedir(texto: str, defecto: str = "") -> str:
    valor = input(f"{texto}{f' [{defecto}]' if defecto else ''}: ").strip()
    return valor or defecto


def pedir_entero(texto: str, defecto: int | None = None, opcional: bool = False) -> int | None:
    valor = pedir(texto, "" if defecto is None else str(defecto))
    if not valor and opcional:
        return None
    try:
        return int(valor)
    except ValueError:
        print("  ✘ Escribe un número.")
        return pedir_entero(texto, defecto, opcional)        # reintento recursivo


def mostrar(canciones: list[Cancion], titulo: str = "", limite: int | None = None) -> None:
    if titulo:
        print(f"\n{titulo}")
    print(LINEA)
    if not canciones:
        print("  (sin resultados)")
    for c in canciones[:limite]:
        print(" ", c.ficha())
    if limite and len(canciones) > limite:
        print(f"  … y {len(canciones) - limite} más")
    print(LINEA)


def ejecutar(accion) -> None:
    """Ejecuta una acción mostrando los errores de negocio sin cerrar la aplicación."""
    try:
        accion()
    except ErrorApp as e:
        print(f"  ✘ {e}")


def menu(titulo: str, opciones: dict[str, tuple[str, callable]]) -> None:
    """Menú genérico recursivo."""
    print(f"\n══ {titulo} ══")
    for clave, (texto, _) in opciones.items():
        print(f"  {clave}. {texto}")
    print("  0. Volver" if titulo != "MENÚ PRINCIPAL" else "  0. Salir")
    eleccion = input("Opción: ").strip()
    if eleccion == "0":                                         # caso base
        return
    if eleccion in opciones:
        ejecutar(opciones[eleccion][1])
    else:
        print("  ✘ Opción no válida")
    menu(titulo, opciones)                                      # llamada recursiva


# ---------------------------------------------------------------- aplicación
class App:
    def __init__(self):
        self.r = Reproductor(inicializar())

    # --- sesión
    def iniciar(self) -> None:
        print("\n♪  REPRODUCTOR DE MÚSICA · Proyecto Integrador  ♪")
        print("Usuarios de prueba:", ", ".join(f"{u[1]} / {u[2]}" for u in USUARIOS_DEMO))
        self.login()
        menu("MENÚ PRINCIPAL", {
            "1": ("Registrar canción", self.registrar),
            "2": ("Buscar canciones", self.menu_buscar),
            "3": ("Listas de reproducción", self.menu_listas),
            "4": ("Reproducir / cola de reproducción", self.menu_reproducir),
            "5": ("Historial de reproducción", self.historial),
            "6": ("Favoritos", self.menu_favoritos),
            "7": ("Ordenar canciones (Quicksort)", self.ordenar),
            "8": ("Búsqueda avanzada", self.busqueda_avanzada),
            "9": ("Seguir artista", self.seguir),
        })
        print("¡Hasta pronto!")

    def login(self) -> None:
        correo = pedir("Correo", USUARIOS_DEMO[0][1])
        clave = pedir("Contraseña", USUARIOS_DEMO[0][2])
        try:
            u = self.r.iniciar_sesion(correo, clave)
            print(f"  ✔ Bienvenida/o, {u['nombre']}. Catálogo: {len(self.r.catalogo)} canciones.")
        except ErrorApp as e:
            print(f"  ✘ {e}")
            self.login()                                         # reintento recursivo

    # --- 1
    def registrar(self) -> None:
        print("\nNueva canción (Enter acepta el valor entre corchetes)")
        c = self.r.registrar_cancion(
            titulo=pedir("Título"), artista=pedir("Artista"), genero=pedir("Género", "Pop"),
            album=pedir("Álbum"), anio=pedir_entero("Año", 2024), mes=pedir_entero("Mes (1-12)", opcional=True),
            sello=pedir("Sello discográfico", ""), compositores=pedir("Compositores", ""),
            productor=pedir("Productor", ""), duracion=pedir_entero("Duración en segundos", opcional=True))
        print(f"  ✔ Registrada con id {c.id}: {c.corta()}  → {c.ruta}")

    # --- 2
    def menu_buscar(self) -> None:
        def exacta():
            res, pasos = self.r.buscar_titulo(pedir("Título exacto"))
            mostrar(res, f"Búsqueda binaria: {pasos} comparaciones sobre {len(self.r.catalogo)} canciones")

        def prefijo():
            res = self.r.buscar_inicio(pedir("El título empieza con"))
            mostrar(res, f"Árbol binario de búsqueda (altura {self.r.catalogo.arbol_titulos.altura()})")

        menu("BUSCAR CANCIONES", {"1": ("Por título exacto (búsqueda binaria)", exacta),
                                  "2": ("Por inicio del título (árbol binario)", prefijo)})

    # --- 3
    def menu_listas(self) -> None:
        def ver():
            for nombre, lista in self.r.listas.items():
                print(f"\n▸ {nombre} ({len(lista)} canciones)")
                lista.recorrer_recursivo(lambda i, c: print(f"    {i}. {c.corta()}"))

        def nombre_lista():
            return pedir("Nombre de la lista")

        menu("LISTAS DE REPRODUCCIÓN", {
            "1": ("Ver mis listas", ver),
            "2": ("Crear lista", lambda: (self.r.crear_lista(nombre_lista()), print("  ✔ Lista creada"))),
            "3": ("Agregar canción a una lista",
                  lambda: (self.r.agregar_a_lista(nombre_lista(), pedir_entero("Id de la canción")), print("  ✔ Agregada"))),
            "4": ("Quitar canción de una lista",
                  lambda: print("  ✔ Quitada:", self.r.quitar_de_lista(nombre_lista(), pedir_entero("Id de la canción")).titulo)),
            "5": ("Mover canción dentro de una lista",
                  lambda: (self.r.mover_en_lista(nombre_lista(), pedir_entero("Posición actual"),
                                                 pedir_entero("Nueva posición")), print("  ✔ Movida"))),
            "6": ("Eliminar lista", lambda: (self.r.eliminar_lista(nombre_lista()), print("  ✔ Eliminada"))),
        })

    # --- 4
    def menu_reproducir(self) -> None:
        def sonando(c):
            print(f"  ▶ Reproduciendo: {c.corta()}   [{c.ruta}]")

        def ver_cola():
            mostrar(list(self.r.cola), f"Cola de reproducción ({len(self.r.cola)} pendientes)")

        menu("REPRODUCCIÓN", {
            "1": ("Reproducir ahora (por id)", lambda: sonando(self.r.reproducir_ahora(pedir_entero("Id")))),
            "2": ("Agregar canción a la cola", lambda: print("  ✔ En cola:", self.r.encolar(pedir_entero("Id")).titulo)),
            "3": ("Agregar lista completa a la cola",
                  lambda: print(f"  ✔ {self.r.encolar_lista(pedir('Nombre de la lista'))} canciones en cola")),
            "4": ("Siguiente canción de la cola", lambda: sonando(self.r.siguiente())),
            "5": ("Ver cola", ver_cola),
            "6": ("Canción anterior (historial)", lambda: sonando(self.r.anterior())),
        })

    # --- 5
    def historial(self) -> None:
        h = self.r.ver_historial()
        actual = f"Sonando: {self.r.actual.corta()}" if self.r.actual else "Nada sonando"
        mostrar(h, f"Historial (pila, la cima es la más reciente) · {actual}")

    # --- 6
    def menu_favoritos(self) -> None:
        def alternar():
            id_c = pedir_entero("Id de la canción")
            quedo = self.r.alternar_favorito(id_c)
            print("  ♥ Agregada a Favoritos" if quedo else "  ♡ Quitada de Favoritos")

        menu("FAVORITOS", {
            "1": ("Ver favoritos", lambda: mostrar(self.r.favoritos(), NOMBRE_FAVORITOS)),
            "2": ("Marcar / desmarcar favorito", alternar),
            "3": ("Reproducir favoritos", lambda: print(f"  ✔ {self.r.encolar_lista(NOMBRE_FAVORITOS)} canciones en cola")),
        })

    # --- 7
    def ordenar(self) -> None:
        campo = pedir(f"Ordenar por ({' | '.join(CAMPOS_ORDEN)})", "titulo")
        desc = pedir("¿Descendente? (s/n)", "n").lower().startswith("s")
        mostrar(self.r.ordenar(campo, desc), f"Ordenado por {campo} ({'desc' if desc else 'asc'}) con Quicksort", 20)

    # --- 8
    def busqueda_avanzada(self) -> None:
        print("\nDeja en blanco lo que no quieras filtrar.")
        q = Consulta(
            texto=pedir("Texto libre (título, artista, álbum, compositor)"),
            genero=pedir("Género") or None,
            decada=pedir_entero("Década (p. ej. 1970)", opcional=True),
            anio_desde=pedir_entero("Año desde", opcional=True),
            anio_hasta=pedir_entero("Año hasta", opcional=True),
            posicion_max=pedir_entero("Solo canciones que llegaron al Top N", opcional=True),
            orden=pedir("Ordenar por (relevancia | anio | popularidad)", "relevancia"),
            limite=pedir_entero("Máximo de resultados", 10),
        )
        r = self.r.busqueda_avanzada(q)
        if r.correcciones:
            print("  ¿Quisiste decir?", ", ".join(f"{k} → {v}" for k, v in r.correcciones.items()))
        print("  Plan:", " | ".join(r.plan))
        mostrar(r.canciones, f"{r.total} coincidencias en {r.tiempo_ms:.2f} ms (se muestran {len(r.canciones)})")

    def seguir(self) -> None:
        print("  ✔ Ahora sigues a", self.r.seguir_artista(pedir("Nombre del artista")))
        print("  Artistas seguidos:", ", ".join(self.r.artistas_seguidos()))


def main() -> None:
    App().iniciar()


if __name__ == "__main__":
    main()
