"""
Lógica de la aplicación: los 8 casos de uso.

| # | Caso de uso                | Estructura / algoritmo principal        |
|---|----------------------------|-----------------------------------------|
| 1 | Registrar canciones        | Arreglo + inserción en BST + BD          |
| 2 | Buscar canciones           | Búsqueda binaria, BST, prefijo           |
| 3 | Crear listas de reproducción | Lista enlazada (persistida en BD)      |
| 4 | Reproducir canciones       | Cola de reproducción                     |
| 5 | Historial de reproducción  | Pila                                     |
| 6 | Favoritos                  | Lista enlazada especial (es_favoritos=1) |
| 7 | Ordenamiento de canciones  | Quicksort                                |
| 8 | Búsqueda eficiente         | Motor de búsqueda avanzada (índices)     |
"""
from __future__ import annotations

import sqlite3

from .algoritmos import normalizar
from .base_datos import hash_contrasena, ruta_archivo, verificar_contrasena
from .busqueda import Consulta, ResultadoBusqueda
from .catalogo import Cancion, Catalogo
from .estructuras import Cola, ListaEnlazada, Pila

NOMBRE_FAVORITOS = "Favoritos"


class ErrorApp(Exception):
    """Error de negocio mostrado al usuario (dato inválido, duplicado, etc.)."""


class Reproductor:
    def __init__(self, con: sqlite3.Connection, catalogo: Catalogo | None = None):
        self.con = con
        self.catalogo = catalogo or Catalogo.desde_bd(con)
        self.usuario: sqlite3.Row | None = None
        self.listas: dict[str, ListaEnlazada] = {}
        self.cola = Cola()
        self.historial = Pila(capacidad=50)
        self.actual: Cancion | None = None

    # ================================================================ sesión
    def iniciar_sesion(self, correo: str, contrasena: str) -> sqlite3.Row:
        fila = self.con.execute("SELECT * FROM usuarios WHERE correo = ?",
                                (correo.strip().lower(),)).fetchone()
        if not fila or not verificar_contrasena(contrasena, fila["contrasena_hash"]):
            raise ErrorApp("Correo o contraseña incorrectos")
        self.usuario = fila
        self._cargar_listas()
        return fila

    def registrar_usuario(self, nombre: str, correo: str, contrasena: str, nacimiento: str) -> int:
        if len(contrasena) < 8:
            raise ErrorApp("La contraseña debe tener al menos 8 caracteres")
        try:
            cur = self.con.execute(
                "INSERT INTO usuarios (nombre, correo, contrasena_hash, fecha_nacimiento) VALUES (?,?,?,?)",
                (nombre.strip(), correo.strip().lower(), hash_contrasena(contrasena), nacimiento))
            self.con.execute("INSERT INTO listas_reproduccion (id_usuario, nombre, es_favoritos) VALUES (?, ?, 1)",
                             (cur.lastrowid, NOMBRE_FAVORITOS))
            self.con.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError as e:
            raise ErrorApp(f"No se pudo registrar el usuario: {e}") from e

    def _requiere_sesion(self) -> int:
        if self.usuario is None:
            raise ErrorApp("Primero inicia sesión")
        return self.usuario["id_usuario"]

    # ================================================== 1. Registrar canciones
    def registrar_cancion(self, titulo: str, artista: str, genero: str, album: str,
                          anio: int, mes: int | None = None, sello: str = "",
                          compositores: str = "", productor: str = "",
                          duracion: int | None = None) -> Cancion:
        titulo, artista, album = titulo.strip(), artista.strip(), album.strip()
        if not titulo or not artista or not album:
            raise ErrorApp("Título, artista y álbum son obligatorios")
        if not 1900 <= int(anio) <= 2100:
            raise ErrorApp("Año fuera de rango")
        if mes is not None and not 1 <= mes <= 12:
            raise ErrorApp("Mes fuera de rango")
        duplicadas = [c for c in self.catalogo.buscar_titulo_binaria(titulo)[0]
                      if normalizar(c.artista) == normalizar(artista)]
        if duplicadas:
            raise ErrorApp(f"La canción ya existe en el catálogo (id {duplicadas[0].id})")

        cur = self.con.cursor()
        cur.execute("INSERT OR IGNORE INTO artistas (nombre, genero) VALUES (?, ?)", (artista, genero.strip()))
        id_artista, genero_bd = cur.execute("SELECT id_artista, genero FROM artistas WHERE nombre = ?",
                                            (artista,)).fetchone()
        cur.execute("INSERT OR IGNORE INTO albumes (id_artista, nombre, sello, fecha_lanzamiento) VALUES (?,?,?,?)",
                    (id_artista, album, sello, f"{int(anio):04d}-{(mes or 1):02d}-01"))
        id_album = cur.execute("SELECT id_album FROM albumes WHERE id_artista = ? AND nombre = ?",
                               (id_artista, album)).fetchone()[0]
        ruta = ruta_archivo(artista, titulo)
        cur.execute("""INSERT INTO pistas (id_album, nombre, duracion, ruta, compositores, productor,
                       anio, mes, racha_semanas, posicion_max, estado_lista)
                       VALUES (?,?,?,?,?,?,?,?,0,NULL,'Sin datos de lista')""",
                    (id_album, titulo, duracion, ruta, compositores, productor, int(anio), mes))
        self.con.commit()
        cancion = Cancion(cur.lastrowid, titulo, artista, genero_bd, album, sello, int(anio), mes,
                          compositores, productor, 0, None, "Sin datos de lista", ruta, duracion)
        self.catalogo.agregar(cancion)
        return cancion

    # ===================================================== 2. Buscar canciones
    def buscar_titulo(self, titulo: str) -> tuple[list[Cancion], int]:
        """Búsqueda binaria exacta sobre el arreglo ordenado por título."""
        return self.catalogo.buscar_titulo_binaria(titulo)

    def buscar_inicio(self, prefijo: str) -> list[Cancion]:
        """Títulos que empiezan con el texto, usando el árbol binario de búsqueda."""
        return self.catalogo.arbol_titulos.buscar_prefijo(normalizar(prefijo))

    # ========================================= 3. Listas de reproducción
    def _cargar_listas(self) -> None:
        self.listas = {}
        id_u = self.usuario["id_usuario"]
        for lista in self.con.execute("SELECT id_lista, nombre FROM listas_reproduccion WHERE id_usuario = ? "
                                      "ORDER BY es_favoritos DESC, fecha_creacion, id_lista", (id_u,)):
            le = ListaEnlazada(lista["nombre"])
            for (id_p,) in self.con.execute("SELECT id_pista FROM lista_pista WHERE id_lista = ? ORDER BY orden",
                                            (lista["id_lista"],)):
                le.agregar(self.catalogo.obtener(id_p))
            self.listas[lista["nombre"]] = le

    def _id_lista(self, nombre: str) -> int:
        fila = self.con.execute("SELECT id_lista FROM listas_reproduccion WHERE id_usuario = ? AND nombre = ?",
                                (self._requiere_sesion(), nombre)).fetchone()
        if not fila:
            raise ErrorApp(f"No existe la lista '{nombre}'")
        return fila[0]

    def _guardar_lista(self, nombre: str) -> None:
        """Persiste el orden actual de la lista enlazada en la tabla lista_pista."""
        id_lista = self._id_lista(nombre)
        self.con.execute("DELETE FROM lista_pista WHERE id_lista = ?", (id_lista,))
        self.con.executemany("INSERT INTO lista_pista (id_lista, id_pista, orden) VALUES (?,?,?)",
                             [(id_lista, c.id, i) for i, c in enumerate(self.listas[nombre], 1)])
        self.con.commit()

    def _lista(self, nombre: str) -> ListaEnlazada:
        if nombre not in self.listas:
            raise ErrorApp(f"No existe la lista '{nombre}'")
        return self.listas[nombre]

    def _cancion(self, id_cancion: int) -> Cancion:
        c = self.catalogo.obtener(int(id_cancion))
        if c is None:
            raise ErrorApp(f"No existe la canción con id {id_cancion}")
        return c

    def crear_lista(self, nombre: str) -> ListaEnlazada:
        id_u = self._requiere_sesion()
        nombre = nombre.strip()
        if not nombre:
            raise ErrorApp("El nombre de la lista no puede estar vacío")
        if nombre in self.listas:
            raise ErrorApp(f"Ya tienes una lista llamada '{nombre}'")
        self.con.execute("INSERT INTO listas_reproduccion (id_usuario, nombre) VALUES (?, ?)", (id_u, nombre))
        self.con.commit()
        self.listas[nombre] = ListaEnlazada(nombre)
        return self.listas[nombre]

    def agregar_a_lista(self, nombre: str, id_cancion: int) -> None:
        lista, c = self._lista(nombre), self._cancion(id_cancion)
        if lista.contiene(lambda x: x.id == c.id):
            raise ErrorApp(f"'{c.titulo}' ya está en '{nombre}'")
        lista.agregar(c)
        self._guardar_lista(nombre)

    def quitar_de_lista(self, nombre: str, id_cancion: int) -> Cancion:
        try:
            c = self._lista(nombre).eliminar(lambda x: x.id == int(id_cancion))
        except ValueError:
            raise ErrorApp("La canción no está en la lista") from None
        self._guardar_lista(nombre)
        return c

    def mover_en_lista(self, nombre: str, origen: int, destino: int) -> None:
        """Posiciones 1..n como las ve el usuario."""
        lista = self._lista(nombre)
        if not (1 <= origen <= len(lista) and 1 <= destino <= len(lista)):
            raise ErrorApp("Posición fuera de rango")
        lista.mover(origen - 1, destino - 1)
        self._guardar_lista(nombre)

    def eliminar_lista(self, nombre: str) -> None:
        if nombre == NOMBRE_FAVORITOS:
            raise ErrorApp("La lista de Favoritos no se puede eliminar")
        self.con.execute("DELETE FROM listas_reproduccion WHERE id_lista = ?", (self._id_lista(nombre),))
        self.con.commit()
        del self.listas[nombre]

    # ================================================ 4. Reproducir canciones
    def encolar(self, id_cancion: int) -> Cancion:
        c = self._cancion(id_cancion)
        self.cola.encolar(c)
        return c

    def encolar_lista(self, nombre: str) -> int:
        lista = self._lista(nombre)
        for c in lista:
            self.cola.encolar(c)
        return len(lista)

    def reproducir(self, cancion: Cancion) -> Cancion:
        """Simula la reproducción y la registra en el historial (pila)."""
        self.actual = cancion
        self.historial.apilar(cancion)
        return cancion

    def reproducir_ahora(self, id_cancion: int) -> Cancion:
        return self.reproducir(self._cancion(id_cancion))

    def siguiente(self) -> Cancion:
        if self.cola.esta_vacia():
            raise ErrorApp("La cola de reproducción está vacía")
        return self.reproducir(self.cola.desencolar())

    # ======================================== 5. Historial de reproducción
    def ver_historial(self) -> list[Cancion]:
        return list(self.historial)                       # de la más reciente a la más antigua

    def anterior(self) -> Cancion:
        """Vuelve a la canción anterior: saca la actual de la pila y reproduce la de la cima."""
        if len(self.historial) < 2:
            raise ErrorApp("No hay una canción anterior en el historial")
        self.historial.desapilar()
        self.actual = self.historial.cima()
        return self.actual

    # ======================================================== 6. Favoritos
    def es_favorito(self, id_cancion: int) -> bool:
        return self._lista(NOMBRE_FAVORITOS).contiene(lambda x: x.id == int(id_cancion))

    def alternar_favorito(self, id_cancion: int) -> bool:
        """Agrega o quita de Favoritos. Devuelve True si quedó como favorito."""
        if self.es_favorito(id_cancion):
            self.quitar_de_lista(NOMBRE_FAVORITOS, id_cancion)
            return False
        self.agregar_a_lista(NOMBRE_FAVORITOS, id_cancion)
        return True

    def favoritos(self) -> list[Cancion]:
        return list(self._lista(NOMBRE_FAVORITOS))

    # ============================================ 7. Ordenamiento (Quicksort)
    def ordenar(self, campo: str = "titulo", descendente: bool = False) -> list[Cancion]:
        try:
            return self.catalogo.ordenar(campo, descendente)
        except ValueError as e:
            raise ErrorApp(str(e)) from None

    # ======================================== 8. Búsqueda eficiente (avanzada)
    def busqueda_avanzada(self, consulta: Consulta) -> ResultadoBusqueda:
        return self.catalogo.motor.buscar(consulta)

    # ==================================================== extra: seguidores
    def seguir_artista(self, artista: str) -> str:
        id_u = self._requiere_sesion()
        fila = self.con.execute("SELECT id_artista, nombre FROM artistas WHERE nombre = ? COLLATE NOCASE",
                                (artista.strip(),)).fetchone()
        if not fila:
            raise ErrorApp(f"No existe el artista '{artista}'")
        self.con.execute("INSERT OR IGNORE INTO seguidores (id_usuario, id_artista) VALUES (?, ?)", (id_u, fila[0]))
        self.con.commit()
        return fila["nombre"]

    def artistas_seguidos(self) -> list[str]:
        return [r[0] for r in self.con.execute(
            """SELECT a.nombre FROM seguidores s JOIN artistas a USING (id_artista)
               WHERE s.id_usuario = ? ORDER BY a.nombre""", (self._requiere_sesion(),))]
