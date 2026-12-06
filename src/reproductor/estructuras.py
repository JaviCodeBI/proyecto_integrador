"""
Estructuras de datos implementadas desde cero.

| Estructura            | Uso en la aplicación     | Operaciones clave (complejidad)               |
|-----------------------|--------------------------|-----------------------------------------------|
| Pila (LIFO)           | Historial de reproducción| apilar O(1), desapilar O(1), cima O(1)        |
| Cola (FIFO)           | Cola de reproducción     | encolar O(1), desencolar O(1)                 |
| ListaEnlazada         | Listas de reproducción   | agregar al final O(1), insertar/eliminar O(n) |
| ArbolBinarioBusqueda  | Índice por título        | buscar O(log n) promedio, recorrido O(n)      |

El catálogo inicial (arreglo) es la lista de Python `Catalogo.canciones`, un arreglo dinámico
con acceso por índice O(1).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterator


# ---------------------------------------------------------------------------
# Nodo genérico enlazado
# ---------------------------------------------------------------------------
@dataclass
class Nodo:
    valor: Any
    siguiente: "Nodo | None" = None


# ---------------------------------------------------------------------------
# PILA  ->  Historial
# ---------------------------------------------------------------------------
class Pila:
    """Pila LIFO con nodos enlazados: el último reproducido queda en la cima."""

    def __init__(self, capacidad: int | None = None):
        self._cima: Nodo | None = None
        self._tamano = 0
        self.capacidad = capacidad

    def apilar(self, valor: Any) -> None:                    # O(1)
        self._cima = Nodo(valor, self._cima)
        self._tamano += 1
        if self.capacidad and self._tamano > self.capacidad:
            self._recortar_fondo()

    def desapilar(self) -> Any:                              # O(1)
        if self.esta_vacia():
            raise IndexError("La pila está vacía")
        nodo = self._cima
        self._cima = nodo.siguiente
        self._tamano -= 1
        return nodo.valor

    def cima(self) -> Any:                                   # O(1)
        if self.esta_vacia():
            raise IndexError("La pila está vacía")
        return self._cima.valor

    def esta_vacia(self) -> bool:
        return self._cima is None

    def _recortar_fondo(self) -> None:
        """Mantiene el historial acotado eliminando el elemento más antiguo."""
        actual = self._cima
        for _ in range(self.capacidad - 1):
            actual = actual.siguiente
        actual.siguiente = None
        self._tamano = self.capacidad

    def __len__(self) -> int:
        return self._tamano

    def __iter__(self) -> Iterator[Any]:                     # de la cima al fondo
        actual = self._cima
        while actual:
            yield actual.valor
            actual = actual.siguiente


# ---------------------------------------------------------------------------
# COLA  ->  Cola de reproducción
# ---------------------------------------------------------------------------
class Cola:
    """Cola FIFO con punteros a frente y final: la primera canción encolada suena primero."""

    def __init__(self):
        self._frente: Nodo | None = None
        self._final: Nodo | None = None
        self._tamano = 0

    def encolar(self, valor: Any) -> None:                   # O(1)
        nodo = Nodo(valor)
        if self._final is None:
            self._frente = self._final = nodo
        else:
            self._final.siguiente = nodo
            self._final = nodo
        self._tamano += 1

    def desencolar(self) -> Any:                             # O(1)
        if self.esta_vacia():
            raise IndexError("La cola está vacía")
        nodo = self._frente
        self._frente = nodo.siguiente
        if self._frente is None:
            self._final = None
        self._tamano -= 1
        return nodo.valor

    def frente(self) -> Any:
        if self.esta_vacia():
            raise IndexError("La cola está vacía")
        return self._frente.valor

    def esta_vacia(self) -> bool:
        return self._frente is None

    def vaciar(self) -> None:
        self._frente = self._final = None
        self._tamano = 0

    def __len__(self) -> int:
        return self._tamano

    def __iter__(self) -> Iterator[Any]:
        actual = self._frente
        while actual:
            yield actual.valor
            actual = actual.siguiente


# ---------------------------------------------------------------------------
# LISTA ENLAZADA  ->  Listas de reproducción
# ---------------------------------------------------------------------------
class ListaEnlazada:
    """Lista simplemente enlazada con referencia a cabeza y cola."""

    def __init__(self, nombre: str = ""):
        self.nombre = nombre
        self._cabeza: Nodo | None = None
        self._cola: Nodo | None = None
        self._tamano = 0

    def agregar(self, valor: Any) -> None:                   # O(1) al final
        nodo = Nodo(valor)
        if self._cabeza is None:
            self._cabeza = self._cola = nodo
        else:
            self._cola.siguiente = nodo
            self._cola = nodo
        self._tamano += 1

    def insertar(self, posicion: int, valor: Any) -> None:   # O(n)
        """Inserta en la posición indicada (0 = al inicio)."""
        if not 0 <= posicion <= self._tamano:
            raise IndexError("Posición fuera de rango")
        if posicion == self._tamano:
            return self.agregar(valor)
        if posicion == 0:
            self._cabeza = Nodo(valor, self._cabeza)
        else:
            previo = self._nodo_en(posicion - 1)
            previo.siguiente = Nodo(valor, previo.siguiente)
        self._tamano += 1

    def eliminar(self, criterio: Callable[[Any], bool]) -> Any:   # O(n)
        """Elimina el primer elemento que cumple el criterio y lo devuelve."""
        previo, actual = None, self._cabeza
        while actual:
            if criterio(actual.valor):
                if previo is None:
                    self._cabeza = actual.siguiente
                else:
                    previo.siguiente = actual.siguiente
                if actual is self._cola:
                    self._cola = previo
                self._tamano -= 1
                return actual.valor
            previo, actual = actual, actual.siguiente
        raise ValueError("Elemento no encontrado")

    def eliminar_en(self, posicion: int) -> Any:
        objetivo = self._nodo_en(posicion)
        return self.eliminar(lambda v, o=objetivo.valor: v is o)

    def mover(self, origen: int, destino: int) -> None:
        valor = self.eliminar_en(origen)
        self.insertar(destino, valor)

    def contiene(self, criterio: Callable[[Any], bool]) -> bool:
        return any(criterio(v) for v in self)

    def obtener(self, posicion: int) -> Any:
        return self._nodo_en(posicion).valor

    def _nodo_en(self, posicion: int) -> Nodo:
        if not 0 <= posicion < self._tamano:
            raise IndexError("Posición fuera de rango")
        actual = self._cabeza
        for _ in range(posicion):
            actual = actual.siguiente
        return actual

    # --- recursividad -------------------------------------------------------
    def recorrer_recursivo(self, visitar: Callable[[int, Any], None]) -> None:
        """Recorre la lista de forma recursiva (caso base: nodo nulo)."""
        def _rec(nodo: Nodo | None, i: int) -> None:
            if nodo is None:
                return
            visitar(i, nodo.valor)
            _rec(nodo.siguiente, i + 1)
        _rec(self._cabeza, 1)

    def __len__(self) -> int:
        return self._tamano

    def __iter__(self) -> Iterator[Any]:
        actual = self._cabeza
        while actual:
            yield actual.valor
            actual = actual.siguiente


# ---------------------------------------------------------------------------
# ÁRBOL BINARIO DE BÚSQUEDA  ->  Índice de títulos
# ---------------------------------------------------------------------------
@dataclass
class NodoArbol:
    clave: str
    valores: list = field(default_factory=list)   # títulos repetidos (distinto artista)
    izq: "NodoArbol | None" = None
    der: "NodoArbol | None" = None


class ArbolBinarioBusqueda:
    """BST con clave = título normalizado. Todas las operaciones son recursivas."""

    def __init__(self):
        self.raiz: NodoArbol | None = None
        self._tamano = 0

    # construcción balanceada a partir de pares ordenados: altura ⌈log2(n+1)⌉
    @classmethod
    def desde_ordenados(cls, pares: list[tuple[str, Any]]) -> "ArbolBinarioBusqueda":
        arbol = cls()
        agrupados: list[tuple[str, list]] = []
        for clave, valor in pares:
            if agrupados and agrupados[-1][0] == clave:
                agrupados[-1][1].append(valor)
            else:
                agrupados.append((clave, [valor]))

        def _construir(ini: int, fin: int) -> NodoArbol | None:
            if ini > fin:
                return None
            medio = (ini + fin) // 2
            clave, valores = agrupados[medio]
            nodo = NodoArbol(clave, list(valores))
            nodo.izq = _construir(ini, medio - 1)
            nodo.der = _construir(medio + 1, fin)
            return nodo

        arbol.raiz = _construir(0, len(agrupados) - 1)
        arbol._tamano = len(pares)
        return arbol

    def insertar(self, clave: str, valor: Any) -> None:      # O(log n) promedio
        def _rec(nodo: NodoArbol | None) -> NodoArbol:
            if nodo is None:
                return NodoArbol(clave, [valor])
            if clave < nodo.clave:
                nodo.izq = _rec(nodo.izq)
            elif clave > nodo.clave:
                nodo.der = _rec(nodo.der)
            else:
                nodo.valores.append(valor)
            return nodo
        self.raiz = _rec(self.raiz)
        self._tamano += 1

    def buscar(self, clave: str) -> list:                    # O(log n) promedio
        def _rec(nodo: NodoArbol | None, pasos: int) -> tuple[list, int]:
            if nodo is None:
                return [], pasos
            if clave == nodo.clave:
                return nodo.valores, pasos + 1
            siguiente = nodo.izq if clave < nodo.clave else nodo.der
            return _rec(siguiente, pasos + 1)
        resultado, self.ultimos_pasos = _rec(self.raiz, 0)
        return list(resultado)

    def buscar_prefijo(self, prefijo: str) -> list:
        """Devuelve, en orden alfabético, los valores cuya clave empieza con el prefijo.
        Poda las ramas que no pueden contener el prefijo."""
        salida: list = []

        def _rec(nodo: NodoArbol | None) -> None:
            if nodo is None:
                return
            if prefijo < nodo.clave[:len(prefijo)] or nodo.clave.startswith(prefijo):
                _rec(nodo.izq)
            if nodo.clave.startswith(prefijo):
                salida.extend(nodo.valores)
            if prefijo > nodo.clave[:len(prefijo)] or nodo.clave.startswith(prefijo):
                _rec(nodo.der)
        _rec(self.raiz)
        return salida

    def inorden(self) -> list:
        """Recorrido in-orden recursivo: devuelve los valores ordenados por clave."""
        salida: list = []

        def _rec(nodo: NodoArbol | None) -> None:
            if nodo:
                _rec(nodo.izq)
                salida.extend(nodo.valores)
                _rec(nodo.der)
        _rec(self.raiz)
        return salida

    def altura(self) -> int:
        def _rec(nodo: NodoArbol | None) -> int:
            return 0 if nodo is None else 1 + max(_rec(nodo.izq), _rec(nodo.der))
        return _rec(self.raiz)

    def __len__(self) -> int:
        return self._tamano
