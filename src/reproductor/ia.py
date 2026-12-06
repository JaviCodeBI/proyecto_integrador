"""
Etapa 2 · Algoritmos de Inteligencia Artificial aplicados al catálogo (implementados desde cero).

2.1 Búsqueda
    * KNN                       -> "canciones similares" a la que está sonando
    * Búsqueda no informada     -> BFS y Costo Uniforme (Dijkstra) en el grafo de similitud
    * Búsqueda informada        -> A* con heurística = distancia directa al objetivo
      Problema: crear una "transición suave" entre dos canciones (de la canción A a la B
      pasando por canciones parecidas).  Estados = canciones, acciones = saltar a un vecino,
      objetivo = llegar a B, costo de ruta = suma de distancias entre canciones consecutivas.
2.2 Clasificación
    * Árbol de decisión (ID3)   -> ¿la canción llegó al Top 10?
    * Bayes ingenuo             -> familia de género a partir del texto de los créditos
    * K-means                   -> perfiles de canciones (época / éxito)
2.3 Aprendizaje automático
    * Supervisado: árbol de decisión y Bayes ingenuo
    * No supervisado: K-means
    * Por refuerzo: agente ε-greedy que aprende qué familia de género recomendar
"""
from __future__ import annotations

import heapq
import math
import random
from collections import Counter, defaultdict, deque
from dataclasses import dataclass

from .algoritmos import normalizar

# ---------------------------------------------------------------------------
# Representación de cada canción como vector de características
# ---------------------------------------------------------------------------
FAMILIA_DE_GENERO = {
    "Rock": "Rock", "Hard Rock": "Rock", "Rock alternativo": "Rock", "Rock psicodélico": "Rock",
    "Rock progresivo": "Rock", "Grunge": "Rock", "Metal": "Rock", "Power Pop": "Rock",
    "Blues Rock": "Rock", "Pop Rock": "Rock",
    "Soul/R&B": "Soul/Funk/Disco", "Funk": "Soul/Funk/Disco", "Disco": "Soul/Funk/Disco",
    "Doo-wop": "Soul/Funk/Disco",
    "Hip-Hop": "Hip-Hop",
    "Pop": "Pop", "Synth-pop": "Pop",
    "Punk": "Punk/New Wave", "New Wave": "Punk/New Wave",
    "Blues": "Raíces", "Country": "Raíces", "Folk Rock": "Raíces", "Reggae": "Raíces",
    "Rock and Roll": "Raíces",
}
FAMILIAS = ["Rock", "Soul/Funk/Disco", "Hip-Hop", "Pop", "Punk/New Wave", "Raíces"]


def familia(genero: str) -> str:
    """Agrupa los 24 géneros del catálogo en 6 familias (géneros nuevos -> 'Pop')."""
    return FAMILIA_DE_GENERO.get(genero, "Pop")


def vector(c, pesos=(1.0, 1.2, 0.6, 0.6)) -> list[float]:
    """[one-hot familia..., año, semanas en lista, posición] escalados a 0-1 y ponderados."""
    w_fam, w_anio, w_racha, w_pos = pesos
    fam = familia(c.genero)
    onehot = [w_fam if fam == f else 0.0 for f in FAMILIAS]
    anio = ((c.anio or 1975) - 1945) / (2010 - 1945)
    racha = min(c.racha, 40) / 40
    pos = (1 - (c.posicion - 1) / 99) if c.posicion else 0.0       # No. 1 -> 1.0, sin lista -> 0
    return onehot + [w_anio * anio, w_racha * racha, w_pos * pos]


def distancia(a: list[float], b: list[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


# ===========================================================================
# 2.1  BÚSQUEDA
# ===========================================================================
class Similitud:
    """KNN + grafo de similitud sobre el catálogo."""

    def __init__(self, canciones, k_grafo: int = 5):
        self.canciones = {c.id: c for c in canciones}
        self.vec = {c.id: vector(c) for c in canciones}
        # Grafo: cada canción se conecta con sus k vecinos más cercanos (no dirigido)
        self.grafo: dict[int, dict[int, float]] = defaultdict(dict)
        for i in self.canciones:
            for j, d in self.knn(i, k_grafo):
                self._unir(i, j, d)
        # Los vecinos cercanos forman "islas" por familia de género; un árbol de expansión
        # mínima (Prim) agrega los puentes más baratos para que todo el grafo quede conectado.
        for i, j, d in self._arbol_expansion_minima():
            self._unir(i, j, d)

    def _unir(self, i: int, j: int, d: float) -> None:
        self.grafo[i][j] = d
        self.grafo[j][i] = d

    def _arbol_expansion_minima(self) -> list[tuple[int, int, float]]:
        """Algoritmo de Prim, O(n²) sobre el grafo completo de distancias."""
        ids = list(self.canciones)
        en_arbol = {ids[0]}
        mejor = {j: (distancia(self.vec[ids[0]], self.vec[j]), ids[0]) for j in ids[1:]}
        aristas = []
        while mejor:
            j, (d, i) = min(mejor.items(), key=lambda t: t[1][0])
            del mejor[j]
            en_arbol.add(j)
            aristas.append((i, j, d))
            for k in mejor:
                dk = distancia(self.vec[j], self.vec[k])
                if dk < mejor[k][0]:
                    mejor[k] = (dk, j)
        return aristas

    # ---------------------------------------------------------------- KNN
    def knn(self, id_cancion: int, k: int = 5) -> list[tuple[int, float]]:
        """Los k puntos más cercanos (distancia euclidiana). Montículo: O(n log k)."""
        v = self.vec[id_cancion]
        return heapq.nsmallest(k, ((j, distancia(v, w)) for j, w in self.vec.items() if j != id_cancion),
                               key=lambda t: t[1])

    def similares(self, id_cancion: int, k: int = 5):
        return [(self.canciones[j], d) for j, d in self.knn(id_cancion, k)]

    # --------------------------------------------- búsqueda no informada
    def bfs(self, inicio: int, meta: int) -> dict:
        """Amplitud: encuentra la ruta con MENOS saltos; ignora el costo."""
        frontera, padre, expandidos = deque([inicio]), {inicio: None}, 0
        while frontera:
            nodo = frontera.popleft()
            expandidos += 1
            if nodo == meta:
                return self._resultado("BFS (no informada)", padre, meta, expandidos)
            for vecino in self.grafo[nodo]:
                if vecino not in padre:
                    padre[vecino] = nodo
                    frontera.append(vecino)
        return self._resultado("BFS (no informada)", {}, meta, expandidos)

    def costo_uniforme(self, inicio: int, meta: int) -> dict:
        """Costo uniforme (Dijkstra): ruta de MENOR costo, sin pistas sobre la meta."""
        return self._a_estrella(inicio, meta, heuristica=lambda n: 0.0, nombre="Costo uniforme (no informada)")

    # ------------------------------------------------ búsqueda informada
    def a_estrella(self, inicio: int, meta: int) -> dict:
        """A*: f(n) = g(n) + h(n), con h(n) = distancia directa de n a la meta.
        Es admisible (nunca sobreestima) por la desigualdad del triángulo, así que la ruta es óptima."""
        objetivo = self.vec[meta]
        return self._a_estrella(inicio, meta, lambda n: distancia(self.vec[n], objetivo), "A* (informada)")

    def _a_estrella(self, inicio, meta, heuristica, nombre) -> dict:
        abiertos = [(heuristica(inicio), 0.0, inicio)]
        g, padre, cerrados, expandidos = {inicio: 0.0}, {inicio: None}, set(), 0
        while abiertos:
            _, costo, nodo = heapq.heappop(abiertos)
            if nodo in cerrados:
                continue
            cerrados.add(nodo)
            expandidos += 1
            if nodo == meta:
                return self._resultado(nombre, padre, meta, expandidos)
            for vecino, d in self.grafo[nodo].items():
                nuevo = costo + d
                if nuevo < g.get(vecino, math.inf):
                    g[vecino], padre[vecino] = nuevo, nodo
                    heapq.heappush(abiertos, (nuevo + heuristica(vecino), nuevo, vecino))
        return self._resultado(nombre, {}, meta, expandidos)

    def _resultado(self, nombre, padre, meta, expandidos) -> dict:
        ruta = []
        nodo = meta if meta in padre else None
        while nodo is not None:
            ruta.append(nodo)
            nodo = padre[nodo]
        ruta.reverse()
        costo = sum(self.grafo[a][b] for a, b in zip(ruta, ruta[1:]))
        return {"algoritmo": nombre, "ruta": [self.canciones[i] for i in ruta],
                "saltos": max(len(ruta) - 1, 0), "costo": round(costo, 3), "nodos_expandidos": expandidos}


# ===========================================================================
# 2.2  CLASIFICACIÓN
# ===========================================================================
def decada(c) -> str:
    return f"{(c.anio or 1970) // 10 * 10}s"


SELLOS_GRANDES = {"columbia", "rca", "atlantic", "capitol", "motown", "elektra", "epic", "warner bros",
                  "geffen", "island", "interscope", "virgin", "mca", "polydor", "sire", "reprise"}


def atributos(c) -> dict:
    """Atributos categóricos que se conocen ANTES del éxito (no se usan racha ni posición)."""
    sello = normalizar(c.sello).split(" ")[0] if c.sello else ""
    return {"decada": decada(c), "familia": familia(c.genero),
            "sello_grande": "sí" if any(normalizar(c.sello).startswith(s) for s in SELLOS_GRANDES) else "no",
            "colaboracion": "sí" if any(k in c.artista.lower() for k in (" and ", "featuring", "&")) else "no"}


def top10(c) -> str:
    return "Top 10" if c.posicion and c.posicion <= 10 else "No Top 10"


def entropia(etiquetas: list) -> float:
    n = len(etiquetas)
    return -sum((k / n) * math.log2(k / n) for k in Counter(etiquetas).values()) if n else 0.0


@dataclass
class NodoDecision:
    atributo: str | None = None
    ramas: dict | None = None
    clase: str | None = None            # hoja
    mayoritaria: str | None = None
    muestras: int = 0


class ArbolDecision:
    """ID3: en cada nodo elige el atributo con mayor ganancia de información."""

    def __init__(self, profundidad_max: int = 3, min_muestras: int = 6):
        self.profundidad_max, self.min_muestras = profundidad_max, min_muestras

    def entrenar(self, X: list[dict], y: list[str]) -> "ArbolDecision":
        self.raiz = self._construir(X, y, list(X[0]), 0)
        return self

    def _construir(self, X, y, atributos_libres, prof) -> NodoDecision:
        mayoritaria = Counter(y).most_common(1)[0][0]
        if len(set(y)) == 1 or not atributos_libres or prof >= self.profundidad_max or len(y) < self.min_muestras:
            return NodoDecision(clase=mayoritaria, mayoritaria=mayoritaria, muestras=len(y))

        def ganancia(a):
            grupos = defaultdict(list)
            for xi, yi in zip(X, y):
                grupos[xi[a]].append(yi)
            return entropia(y) - sum(len(g) / len(y) * entropia(g) for g in grupos.values())

        mejor = max(atributos_libres, key=ganancia)
        if ganancia(mejor) <= 1e-9:
            return NodoDecision(clase=mayoritaria, mayoritaria=mayoritaria, muestras=len(y))
        nodo = NodoDecision(atributo=mejor, ramas={}, mayoritaria=mayoritaria, muestras=len(y))
        for valor in sorted({xi[mejor] for xi in X}):
            idx = [i for i, xi in enumerate(X) if xi[mejor] == valor]
            nodo.ramas[valor] = self._construir([X[i] for i in idx], [y[i] for i in idx],
                                                [a for a in atributos_libres if a != mejor], prof + 1)
        # Poda: si todas las ramas son hojas con la misma clase, la pregunta no aporta nada
        hojas = {h.clase for h in nodo.ramas.values()}
        if None not in hojas and len(hojas) == 1:
            return NodoDecision(clase=hojas.pop(), mayoritaria=mayoritaria, muestras=len(y))
        return nodo

    def predecir(self, x: dict) -> str:
        nodo = self.raiz
        while nodo.clase is None:
            nodo = nodo.ramas.get(x[nodo.atributo])
            if nodo is None:
                return self.raiz.mayoritaria
        return nodo.clase

    def texto(self) -> str:
        """Representación del árbol (recorrido recursivo)."""
        lineas = []

        def _rec(nodo, sangria, etiqueta):
            if nodo.clase is not None:
                lineas.append(f"{sangria}{etiqueta}→ {nodo.clase}  ({nodo.muestras} canciones)")
            else:
                lineas.append(f"{sangria}{etiqueta}¿{nodo.atributo}?  ({nodo.muestras} canciones)")
                for valor, hijo in nodo.ramas.items():
                    _rec(hijo, sangria + "    ", f"[{valor}] ")
        _rec(self.raiz, "", "")
        return "\n".join(lineas)


class BayesIngenuo:
    """Multinomial con suavizado de Laplace: P(clase|palabras) ∝ P(clase)·Π P(palabra|clase)."""

    def entrenar(self, textos: list[str], clases: list[str]) -> "BayesIngenuo":
        self.previa = Counter(clases)
        self.conteos = defaultdict(Counter)
        for t, c in zip(textos, clases):
            self.conteos[c].update(normalizar(t).split())
        self.vocabulario = {p for cnt in self.conteos.values() for p in cnt}
        self.totales = {c: sum(cnt.values()) for c, cnt in self.conteos.items()}
        self.n = len(clases)
        return self

    def probabilidades(self, texto: str) -> dict[str, float]:
        palabras = [p for p in normalizar(texto).split() if p in self.vocabulario]
        V = len(self.vocabulario)
        log_p = {c: math.log(self.previa[c] / self.n) +
                 sum(math.log((self.conteos[c][p] + 1) / (self.totales[c] + V)) for p in palabras)
                 for c in self.previa}
        maximo = max(log_p.values())
        expo = {c: math.exp(v - maximo) for c, v in log_p.items()}
        total = sum(expo.values())
        return dict(sorted(((c, v / total) for c, v in expo.items()), key=lambda t: -t[1]))

    def predecir(self, texto: str) -> str:
        return next(iter(self.probabilidades(texto)))


def texto_creditos(c) -> str:
    return f"{c.artista} {c.album} {c.compositores} {c.productor} {c.sello}"


class KMeans:
    """Agrupa vectores en k grupos minimizando la distancia a la media (centroide)."""

    def __init__(self, k: int = 4, iteraciones: int = 100, semilla: int = 7):
        self.k, self.iteraciones, self.rng = k, iteraciones, random.Random(semilla)

    def entrenar(self, puntos: list[list[float]]) -> "KMeans":
        # inicialización k-means++: centroides alejados entre sí
        self.centroides = [self.rng.choice(puntos)]
        while len(self.centroides) < self.k:
            d2 = [min(distancia(p, c) ** 2 for c in self.centroides) for p in puntos]
            self.centroides.append(self.rng.choices(puntos, weights=d2)[0])
        for self.iter_usadas in range(1, self.iteraciones + 1):
            self.etiquetas = [self.predecir(p) for p in puntos]
            nuevos = []
            for g in range(self.k):
                miembros = [p for p, e in zip(puntos, self.etiquetas) if e == g] or [self.centroides[g]]
                nuevos.append([sum(col) / len(miembros) for col in zip(*miembros)])
            if nuevos == self.centroides:
                break                                              # convergió
            self.centroides = nuevos
        self.inercia = sum(distancia(p, self.centroides[e]) ** 2 for p, e in zip(puntos, self.etiquetas))
        return self

    def predecir(self, p: list[float]) -> int:
        return min(range(self.k), key=lambda g: distancia(p, self.centroides[g]))


def vector_perfil(c) -> list[float]:
    """Para K-means: época y éxito comercial (0-1)."""
    return [((c.anio or 1975) - 1945) / 65, min(c.racha, 40) / 40,
            (1 - (c.posicion - 1) / 99) if c.posicion else 0.0]


# ===========================================================================
# 2.3  APRENDIZAJE POR REFUERZO
# ===========================================================================
class AgenteRecomendador:
    """Bandido multibrazo ε-greedy.
    Acción = recomendar una familia de género; recompensa = 1 si el usuario escucha la canción
    completa, 0 si la salta. Con probabilidad ε explora; si no, explota la mejor estimación."""

    def __init__(self, acciones: list[str], epsilon: float = 0.1, semilla: int = 3):
        self.acciones, self.epsilon, self.rng = acciones, epsilon, random.Random(semilla)
        self.valor = {a: 0.0 for a in acciones}
        self.veces = {a: 0 for a in acciones}

    def elegir(self) -> str:
        if self.rng.random() < self.epsilon or not any(self.veces.values()):
            return self.rng.choice(self.acciones)                    # explorar
        return max(self.acciones, key=lambda a: self.valor[a])       # explotar

    def aprender(self, accion: str, recompensa: float) -> None:
        self.veces[accion] += 1
        # promedio incremental: Q ← Q + (r − Q)/n
        self.valor[accion] += (recompensa - self.valor[accion]) / self.veces[accion]


def evaluar_exactitud(predicciones: list, reales: list) -> float:
    return sum(p == r for p, r in zip(predicciones, reales)) / len(reales)
