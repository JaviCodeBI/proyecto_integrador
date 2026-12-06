"""
Catálogo de canciones en memoria.

* `canciones`        : ARREGLO (lista de Python) con el catálogo inicial, acceso por índice O(1).
* `por_titulo`       : copia ordenada con QUICKSORT, base de la BÚSQUEDA BINARIA.
* `arbol_titulos`    : ÁRBOL BINARIO DE BÚSQUEDA con clave = título normalizado.
* `motor`            : índice invertido para la búsqueda avanzada (ver busqueda.py).
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .algoritmos import busqueda_binaria, normalizar, quicksort, rango_prefijo
from .estructuras import ArbolBinarioBusqueda


@dataclass
class Cancion:
    id: int
    titulo: str
    artista: str
    genero: str
    album: str
    sello: str
    anio: int | None
    mes: int | None
    compositores: str
    productor: str
    racha: int
    posicion: int | None
    estado: str
    ruta: str
    duracion: int | None = None

    @property
    def clave_titulo(self) -> str:
        return normalizar(self.titulo)

    def corta(self) -> str:
        return f"{self.titulo} — {self.artista} ({self.anio})"

    def ficha(self) -> str:
        pos = f"No. {self.posicion}" if self.posicion else self.estado
        return (f"[{self.id:>3}] {self.titulo:<42.42} {self.artista:<30.30} {self.anio or '':>4}  "
                f"{self.genero:<16.16} {self.racha:>2} sem  {pos}")


# Campos por los que se puede ordenar. Los nulos van siempre al final.
CAMPOS_ORDEN = {
    "titulo":   lambda c: normalizar(c.titulo),
    "artista":  lambda c: (normalizar(c.artista), normalizar(c.titulo)),
    "anio":     lambda c: (c.anio or 0, c.mes or 0),
    "genero":   lambda c: (normalizar(c.genero), normalizar(c.artista)),
    "racha":    lambda c: c.racha,
    "posicion": lambda c: (c.posicion or 999, -c.racha),
}


class Catalogo:
    def __init__(self, canciones: list[Cancion]):
        self.canciones: list[Cancion] = list(canciones)          # arreglo
        self._por_id = {c.id: c for c in self.canciones}
        self._reindexar()

    # ---------------------------------------------------------------- carga
    @classmethod
    def desde_bd(cls, con: sqlite3.Connection) -> "Catalogo":
        filas = con.execute("""
            SELECT p.id_pista, p.nombre AS titulo, ar.nombre AS artista, ar.genero,
                   al.nombre AS album, al.sello, p.anio, p.mes, p.compositores, p.productor,
                   p.racha_semanas, p.posicion_max, p.estado_lista, p.ruta, p.duracion
            FROM pistas p
            JOIN albumes  al ON al.id_album   = p.id_album
            JOIN artistas ar ON ar.id_artista = al.id_artista
            ORDER BY p.id_pista""").fetchall()
        return cls([Cancion(*tuple(f)) for f in filas])

    def _reindexar(self) -> None:
        from .busqueda import MotorBusqueda
        self.por_titulo = quicksort(self.canciones, CAMPOS_ORDEN["titulo"])
        self.arbol_titulos = ArbolBinarioBusqueda.desde_ordenados(
            [(c.clave_titulo, c) for c in self.por_titulo])
        self.motor = MotorBusqueda(self.canciones)

    # ------------------------------------------------------------- consultas
    def obtener(self, id_cancion: int) -> Cancion | None:
        return self._por_id.get(id_cancion)

    def agregar(self, cancion: Cancion) -> None:
        """Agrega al arreglo y actualiza todos los índices."""
        self.canciones.append(cancion)
        self._por_id[cancion.id] = cancion
        self.arbol_titulos.insertar(cancion.clave_titulo, cancion)   # inserción O(log n)
        self.por_titulo = quicksort(self.canciones, CAMPOS_ORDEN["titulo"])
        self.motor.indexar(cancion)

    def buscar_titulo_binaria(self, titulo: str) -> tuple[list[Cancion], int]:
        """Búsqueda binaria exacta; devuelve también las canciones con el mismo título."""
        objetivo = normalizar(titulo)
        clave = CAMPOS_ORDEN["titulo"]
        i, pasos = busqueda_binaria(self.por_titulo, objetivo, clave)
        if i < 0:
            return [], pasos
        ini = fin = i                                   # expandir por títulos repetidos
        while ini > 0 and clave(self.por_titulo[ini - 1]) == objetivo:
            ini -= 1
        while fin < len(self.por_titulo) - 1 and clave(self.por_titulo[fin + 1]) == objetivo:
            fin += 1
        return self.por_titulo[ini:fin + 1], pasos

    def buscar_prefijo(self, prefijo: str) -> list[Cancion]:
        return rango_prefijo(self.por_titulo, normalizar(prefijo), CAMPOS_ORDEN["titulo"])

    def buscar_arbol(self, titulo: str) -> list[Cancion]:
        return self.arbol_titulos.buscar(normalizar(titulo))

    def ordenar(self, campo: str = "titulo", descendente: bool = False) -> list[Cancion]:
        if campo not in CAMPOS_ORDEN:
            raise ValueError(f"Campo no válido. Opciones: {', '.join(CAMPOS_ORDEN)}")
        if campo == "posicion":            # las canciones sin posición siempre al final
            con = [c for c in self.canciones if c.posicion]
            sin = [c for c in self.canciones if not c.posicion]
            return quicksort(con, CAMPOS_ORDEN[campo], descendente) + quicksort(sin, CAMPOS_ORDEN["titulo"])
        return quicksort(self.canciones, CAMPOS_ORDEN[campo], descendente)

    def __len__(self) -> int:
        return len(self.canciones)
