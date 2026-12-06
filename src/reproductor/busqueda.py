"""
Inciso h) Algoritmo de BÚSQUEDA AVANZADA.

Necesidad: con un catálogo masivo, el usuario escribe algo incompleto o con errores
("beatels love", "nirvan 199") y espera resultados útiles al instante; si no los obtiene,
abandona la aplicación.

Estrategia (todo el trabajo pesado se hace UNA vez al indexar):

1. Índice invertido     palabra -> {ids}  por campo (título, artista, álbum, créditos). Buscar = O(1).
2. Índices de facetas   género -> {ids}, década -> {ids}, y un arreglo ordenado por año para
                        rangos con búsqueda binaria O(log n).
3. Vocabulario ordenado para autocompletar la última palabra con búsqueda binaria (prefijo).
4. Tolerancia a errores: si una palabra no existe, se busca la más parecida con distancia
   de edición (Levenshtein ≤ 1 o 2) y se informa "¿Quisiste decir…?".
5. Combinación: intersección de conjuntos (AND); si queda vacía, unión (OR) con menor puntaje.
6. Filtros: se aplican como intersecciones de conjuntos, primero los más selectivos.
7. Ranking: puntaje por campo (título 5, artista 3, álbum 2, créditos 1) + frase exacta
   + popularidad (posición alcanzada y semanas en lista). Top-k con un montículo: O(m log k).

Complejidad de una consulta: O(t + m log k) con t = palabras de la consulta,
m = candidatos tras filtrar y k = resultados pedidos; sin recorrer todo el catálogo.
"""
from __future__ import annotations

import heapq
import time
from collections import defaultdict
from dataclasses import dataclass, field

from .algoritmos import distancia_edicion, limite_inferior, normalizar, quicksort, rango_prefijo

PESOS = {"titulo": 5.0, "artista": 3.0, "album": 2.0, "creditos": 1.0}
PALABRAS_VACIAS = {"the", "a", "an", "of", "and", "in", "on", "to", "el", "la", "los",
                   "las", "de", "del", "y", "en", "un", "una"}


@dataclass
class Consulta:
    texto: str = ""
    artista: str | None = None
    genero: str | None = None
    anio_desde: int | None = None
    anio_hasta: int | None = None
    decada: int | None = None              # p. ej. 1960
    solo_numero_uno: bool = False
    posicion_max: int | None = None        # p. ej. 10 -> solo Top 10
    racha_min: int | None = None           # semanas mínimas en lista
    orden: str = "relevancia"              # relevancia | anio | popularidad
    limite: int = 10


@dataclass
class ResultadoBusqueda:
    canciones: list
    total: int
    tiempo_ms: float
    correcciones: dict = field(default_factory=dict)
    plan: list = field(default_factory=list)


class MotorBusqueda:
    def __init__(self, canciones):
        self.canciones = {}
        self.indice = {campo: defaultdict(set) for campo in PESOS}
        self.por_genero = defaultdict(set)
        self.por_decada = defaultdict(set)
        self.por_artista = defaultdict(set)
        for c in canciones:
            self.indexar(c, reconstruir=False)
        self._reconstruir_ordenados()

    # ------------------------------------------------------------- indexación
    @staticmethod
    def _tokens(texto: str) -> list[str]:
        return [t for t in normalizar(texto).split() if t not in PALABRAS_VACIAS]

    def indexar(self, c, reconstruir: bool = True) -> None:
        self.canciones[c.id] = c
        campos = {"titulo": c.titulo, "artista": c.artista, "album": c.album,
                  "creditos": f"{c.compositores} {c.productor}"}
        for campo, texto in campos.items():
            for tok in self._tokens(texto):
                self.indice[campo][tok].add(c.id)
        self.por_genero[normalizar(c.genero)].add(c.id)
        self.por_artista[normalizar(c.artista)].add(c.id)
        if c.anio:
            self.por_decada[c.anio // 10 * 10].add(c.id)
        if reconstruir:
            self._reconstruir_ordenados()

    def _reconstruir_ordenados(self) -> None:
        self.vocabulario = quicksort({t for idx in self.indice.values() for t in idx})
        self.por_anio = quicksort([c for c in self.canciones.values() if c.anio],
                                  lambda c: c.anio)

    # ---------------------------------------------------------- resolución
    def _resolver_palabra(self, tok: str, es_ultima: bool) -> tuple[list[str], str]:
        """Devuelve las palabras del vocabulario que representan `tok` y cómo se resolvió."""
        existe = any(tok in idx for idx in self.indice.values())
        if es_ultima and len(tok) >= 2:                       # autocompletar la última palabra
            completas = [v for v in rango_prefijo(self.vocabulario, tok) if v != tok][:15]
            if completas:
                return ([tok] if existe else []) + completas, "exacta+prefijo" if existe else "prefijo"
        if existe:
            return [tok], "exacta"
        limite = 1 if len(tok) <= 5 else 2                    # tolerancia a errores
        candidatas = [(distancia_edicion(tok, v, limite), v) for v in self.vocabulario
                      if abs(len(v) - len(tok)) <= limite]
        mejores = sorted(d for d in candidatas if d[0] <= limite)
        if mejores:
            d_min = mejores[0][0]
            return [v for d, v in mejores if d == d_min][:3], "aproximada"
        return [], "sin coincidencia"

    def _puntaje_palabras(self, palabras: list[str], factor: float) -> dict[int, float]:
        """Suma el peso de cada campo donde aparece la palabra (una vez por campo)."""
        puntos: dict[int, float] = defaultdict(float)
        for campo, peso in PESOS.items():
            ids = set().union(*(self.indice[campo].get(p, set()) for p in palabras))
            for i in ids:
                puntos[i] += peso * factor
        return puntos

    def _rango_anios(self, desde: int, hasta: int) -> set[int]:
        ini = limite_inferior(self.por_anio, desde, lambda c: c.anio)
        fin = limite_inferior(self.por_anio, hasta + 1, lambda c: c.anio)
        return {c.id for c in self.por_anio[ini:fin]}

    # ---------------------------------------------------------------- buscar
    def buscar(self, q: Consulta) -> ResultadoBusqueda:
        t0 = time.perf_counter()
        plan, correcciones = [], {}
        tokens = self._tokens(q.texto)

        # 1) Texto libre -> conjuntos de candidatos con puntaje
        puntajes_por_token = []
        for n, tok in enumerate(tokens):
            palabras, modo = self._resolver_palabra(tok, n == len(tokens) - 1)
            factor = {"exacta": 1.0, "exacta+prefijo": 1.0, "prefijo": 0.8, "aproximada": 0.6}.get(modo, 0)
            if modo == "aproximada":
                correcciones[tok] = " / ".join(palabras)
            plan.append(f"'{tok}' → {modo}" + (f" ({', '.join(palabras[:3])})" if modo != "exacta" else ""))
            puntajes_por_token.append(self._puntaje_palabras(palabras, factor))

        if tokens:
            conjuntos = [set(p) for p in puntajes_por_token]
            candidatos = set.intersection(*conjuntos) if all(conjuntos) else set()
            if not candidatos:
                candidatos = set().union(*conjuntos)
                if candidatos:
                    plan.append("sin coincidencia de todas las palabras → se usa unión (OR)")
            else:
                plan.append(f"intersección AND → {len(candidatos)} candidatos")
        else:
            candidatos = set(self.canciones)
            plan.append(f"sin texto → {len(candidatos)} candidatos")

        # 2) Filtros (intersecciones de conjuntos, primero los más selectivos)
        filtros = []
        if q.artista:
            ids = set().union(*(v for k, v in self.por_artista.items() if normalizar(q.artista) in k))
            filtros.append((f"artista~'{q.artista}'", ids))
        if q.genero:
            ids = set().union(*(v for k, v in self.por_genero.items() if normalizar(q.genero) in k))
            filtros.append((f"género~'{q.genero}'", ids))
        if q.decada:
            filtros.append((f"década {q.decada}s", self.por_decada.get(q.decada, set())))
        if q.anio_desde or q.anio_hasta:
            filtros.append((f"años {q.anio_desde or '…'}-{q.anio_hasta or '…'}",
                            self._rango_anios(q.anio_desde or 0, q.anio_hasta or 9999)))
        tope = 1 if q.solo_numero_uno else q.posicion_max
        if tope:
            filtros.append((f"posición ≤ {tope}",
                            {i for i, c in self.canciones.items() if c.posicion and c.posicion <= tope}))
        if q.racha_min:
            filtros.append((f"racha ≥ {q.racha_min}",
                            {i for i, c in self.canciones.items() if c.racha >= q.racha_min}))
        for nombre, ids in sorted(filtros, key=lambda f: len(f[1])):
            candidatos &= ids
            plan.append(f"filtro {nombre} → {len(candidatos)}")

        # 3) Ranking y top-k
        frase = normalizar(q.texto)

        def puntaje(i: int) -> float:
            c = self.canciones[i]
            base = sum(p.get(i, 0) for p in puntajes_por_token)
            if frase and frase in normalizar(c.titulo):
                base += 5                                          # frase exacta en el título
            popularidad = ((101 - c.posicion) / 100 if c.posicion else 0) + c.racha / 50
            return base + popularidad

        if q.orden == "anio":
            mejores = heapq.nsmallest(q.limite, candidatos,
                                      key=lambda i: (self.canciones[i].anio or 9999, i))
        elif q.orden == "popularidad":
            mejores = heapq.nsmallest(q.limite, candidatos,
                                      key=lambda i: (self.canciones[i].posicion or 999, -self.canciones[i].racha))
        else:
            mejores = heapq.nlargest(q.limite, candidatos, key=lambda i: (puntaje(i), -i))

        return ResultadoBusqueda(
            canciones=[self.canciones[i] for i in mejores],
            total=len(candidatos),
            tiempo_ms=(time.perf_counter() - t0) * 1000,
            correcciones=correcciones,
            plan=plan,
        )
