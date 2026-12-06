"""
Algoritmos de ordenamiento y búsqueda.

* quicksort            -> Ordenamiento de canciones          O(n log n) promedio, O(log n) memoria
* busqueda_binaria     -> Buscar canción por título exacto    O(log n)
* rango_prefijo        -> Buscar títulos que empiezan con...  O(log n + k)
* distancia_edicion    -> Tolerancia a errores de escritura   O(|a|·|b|)

Todas las funciones reciben una `clave` (función) para decidir por qué campo trabajar.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Callable, Sequence

Clave = Callable[[Any], Any]


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni signos: 'Can't Help' -> 'cant help'."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    texto = re.sub(r"[’'`]", "", texto.lower())
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


# ---------------------------------------------------------------------------
# QUICKSORT (recursivo, in-place)
# ---------------------------------------------------------------------------
def quicksort(datos: Sequence, clave: Clave = lambda x: x, descendente: bool = False) -> list:
    """Devuelve una copia ordenada. Pivote = mediana de tres; partición de tres vías
    (menores | iguales | mayores) para manejar bien los valores repetidos."""
    arreglo = list(datos)
    llaves = [clave(x) for x in arreglo]          # se calcula la clave una sola vez por elemento

    def mayor(a, b):   # compara respetando el sentido del orden
        return a < b if descendente else a > b

    def _ordenar(ini: int, fin: int) -> None:
        while ini < fin:
            # --- mediana de tres como pivote (evita el peor caso con datos ya ordenados)
            medio = (ini + fin) // 2
            trio = sorted([(llaves[ini], ini), (llaves[medio], medio), (llaves[fin], fin)],
                          key=lambda t: t[0], reverse=descendente)
            pivote = trio[1][0]
            # --- partición de tres vías (Dijkstra)
            lt, i, gt = ini, ini, fin
            while i <= gt:
                if mayor(pivote, llaves[i]):           # llaves[i] va antes que el pivote
                    _intercambiar(lt, i); lt += 1; i += 1
                elif mayor(llaves[i], pivote):         # llaves[i] va después
                    _intercambiar(i, gt); gt -= 1
                else:
                    i += 1
            # --- recursión sobre la parte más pequeña; la grande se itera (pila O(log n))
            if lt - ini < fin - gt:
                _ordenar(ini, lt - 1); ini = gt + 1
            else:
                _ordenar(gt + 1, fin); fin = lt - 1

    def _intercambiar(a: int, b: int) -> None:
        arreglo[a], arreglo[b] = arreglo[b], arreglo[a]
        llaves[a], llaves[b] = llaves[b], llaves[a]

    _ordenar(0, len(arreglo) - 1)
    return arreglo


# ---------------------------------------------------------------------------
# BÚSQUEDA BINARIA (requiere arreglo ordenado por la misma clave)
# ---------------------------------------------------------------------------
def busqueda_binaria(ordenado: Sequence, objetivo: Any, clave: Clave = lambda x: x) -> tuple[int, int]:
    """Versión recursiva. Devuelve (índice o -1, número de comparaciones)."""
    def _rec(ini: int, fin: int, pasos: int) -> tuple[int, int]:
        if ini > fin:                                   # caso base: no está
            return -1, pasos
        medio = (ini + fin) // 2
        valor = clave(ordenado[medio])
        if valor == objetivo:                           # caso base: encontrado
            return medio, pasos + 1
        if objetivo < valor:
            return _rec(ini, medio - 1, pasos + 1)      # mitad izquierda
        return _rec(medio + 1, fin, pasos + 1)          # mitad derecha
    return _rec(0, len(ordenado) - 1, 0)


def limite_inferior(ordenado: Sequence, objetivo: Any, clave: Clave = lambda x: x) -> int:
    """Primer índice cuyo valor es >= objetivo (versión iterativa)."""
    ini, fin = 0, len(ordenado)
    while ini < fin:
        medio = (ini + fin) // 2
        if clave(ordenado[medio]) < objetivo:
            ini = medio + 1
        else:
            fin = medio
    return ini


def rango_prefijo(ordenado: Sequence, prefijo: str, clave: Clave = lambda x: x) -> list:
    """Todos los elementos cuya clave empieza con `prefijo`: dos búsquedas binarias."""
    ini = limite_inferior(ordenado, prefijo, clave)
    fin = limite_inferior(ordenado, prefijo + "￿", clave)
    return list(ordenado[ini:fin])


# ---------------------------------------------------------------------------
# DISTANCIA DE EDICIÓN (Levenshtein) con corte temprano
# ---------------------------------------------------------------------------
def distancia_edicion(a: str, b: str, maximo: int = 2) -> int:
    """Número mínimo de inserciones, borrados o sustituciones para convertir a en b.
    Programación dinámica con dos filas; corta en cuanto la distancia supera `maximo`."""
    if abs(len(a) - len(b)) > maximo:
        return maximo + 1
    previa = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        actual = [i]
        for j, cb in enumerate(b, 1):
            actual.append(min(previa[j] + 1, actual[j - 1] + 1, previa[j - 1] + (ca != cb)))
        if min(actual) > maximo:
            return maximo + 1
        previa = actual
    return previa[-1]
