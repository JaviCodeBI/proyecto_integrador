"""Pruebas de la Etapa 2 (reproductor y algoritmos de IA):  python -m pytest -q"""
import os
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")          # permite probar sin tarjeta de sonido
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from reproductor import ia
from reproductor.base_datos import inicializar
from reproductor.catalogo import Catalogo

pygame = pytest.importorskip("pygame")


# ------------------------------------------------------------ reproductor
@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    destino = tmp_path_factory.mktemp("musica")
    origen = RAIZ / "musica_demo"
    if not origen.exists() or not any(origen.iterdir()):
        import subprocess
        subprocess.run([sys.executable, str(RAIZ / "herramientas" / "generar_audios_demo.py")], check=True)
    for f in origen.iterdir():
        shutil.copy(f, destino / f.name)
    (destino / "notas.txt").write_text("no es audio")         # debe ignorarse
    return destino


@pytest.fixture
def motor(carpeta):
    from reproductor.gui import MotorAudio
    m = MotorAudio()
    m.cargar_carpeta(str(carpeta))
    yield m
    m.detener()


def test_titulo_desde_archivo():
    from reproductor.gui import formato_tiempo, titulo_desde_archivo
    assert titulo_desde_archivo("/x/03 - Lluvia de Campanas.ogg") == "Lluvia de Campanas"
    assert titulo_desde_archivo("Penny Lane.mp3") == "Penny Lane"
    assert formato_tiempo(125.7) == "02:05" and formato_tiempo(None) == "--:--"


def test_carga_solo_audio_ordenado(motor):
    nombres = [os.path.basename(r) for r in motor.lista]
    assert len(nombres) == 6 and nombres == sorted(nombres)
    assert all(n.lower().endswith((".mp3", ".wav", ".ogg")) for n in nombres)
    assert motor.titulo_actual == "Amanecer en Do"


def test_duracion_de_cada_formato(motor):
    for ruta in motor.lista:
        assert 10 < motor.duracion(ruta) < 20


def test_reproducir_pausar_continuar_detener(motor):
    motor.reproducir()
    assert motor.estado == "reproduciendo"
    motor.pausar()
    assert motor.estado == "pausado"
    motor.reproducir()                                  # continúa
    assert motor.estado == "reproduciendo"
    motor.detener()
    assert motor.estado == "detenido" and motor.posicion() == 0


def test_siguiente_anterior_circular(motor):
    motor.reproducir()
    motor.siguiente()
    assert motor.indice == 1
    motor.anterior()                                    # < 3 s: va a la anterior
    assert motor.indice == 0
    motor.anterior()                                    # desde la primera vuelve a la última
    assert motor.indice == len(motor.lista) - 1
    assert list(motor.historial)[0] == motor.ruta_actual


def test_avanzar_devolver_y_volumen(motor):
    motor.reproducir()
    motor.mover(10)
    assert motor.posicion() >= 10
    motor.mover(-30)
    assert motor.posicion() < 1
    motor.fijar_volumen(1.7)
    assert motor.volumen == 1.0
    assert abs(pygame.mixer.music.get_volume() - 1.0) < 0.01


# ------------------------------------------------------------ IA
@pytest.fixture(scope="module")
def catalogo(tmp_path_factory):
    con = inicializar(tmp_path_factory.mktemp("bd") / "ia.db")
    return Catalogo.desde_bd(con)


def test_familias_cubren_todos_los_generos(catalogo):
    assert {c.genero for c in catalogo.canciones} <= set(ia.FAMILIA_DE_GENERO)


def test_knn_similares(catalogo):
    sim = ia.Similitud(catalogo.canciones)
    juicy = catalogo.buscar_titulo_binaria("juicy")[0][0]
    vecinos = sim.similares(juicy.id, 5)
    assert len(vecinos) == 5 and juicy not in [c for c, _ in vecinos]
    assert [d for _, d in vecinos] == sorted(d for _, d in vecinos)
    assert all(ia.familia(c.genero) == "Hip-Hop" for c, _ in vecinos[:3])


def test_busqueda_informada_vs_no_informada(catalogo):
    sim = ia.Similitud(catalogo.canciones)
    a = catalogo.buscar_titulo_binaria("the twist")[0][0].id
    b = catalogo.buscar_titulo_binaria("in da club")[0][0].id
    bfs, ucs, astar = sim.bfs(a, b), sim.costo_uniforme(a, b), sim.a_estrella(a, b)
    assert astar["ruta"][0].id == a and astar["ruta"][-1].id == b
    assert astar["costo"] == ucs["costo"]                       # A* es óptimo
    assert astar["nodos_expandidos"] <= ucs["nodos_expandidos"] # y explora menos
    assert bfs["saltos"] <= astar["saltos"]                     # BFS: menos saltos
    assert bfs["costo"] >= astar["costo"]


def test_arbol_decision_supera_linea_base(catalogo):
    cs = catalogo.canciones[:]
    random.Random(42).shuffle(cs)
    corte = int(0.7 * len(cs))
    entr, prueba = cs[:corte], cs[corte:]
    arbol = ia.ArbolDecision().entrenar([ia.atributos(c) for c in entr], [ia.top10(c) for c in entr])
    reales = [ia.top10(c) for c in prueba]
    exactitud = ia.evaluar_exactitud([arbol.predecir(ia.atributos(c)) for c in prueba], reales)
    linea_base = Counter(reales).most_common(1)[0][1] / len(reales)
    assert exactitud > linea_base
    assert "¿familia?" in arbol.texto()


def test_bayes_ingenuo_probabilidades(catalogo):
    cs = catalogo.canciones
    nb = ia.BayesIngenuo().entrenar([ia.texto_creditos(c) for c in cs], [ia.familia(c.genero) for c in cs])
    probs = nb.probabilidades("Dr. Dre Death Row Snoop")
    assert abs(sum(probs.values()) - 1) < 1e-9
    assert next(iter(probs)) == "Hip-Hop"


def test_kmeans_converge(catalogo):
    puntos = [ia.vector_perfil(c) for c in catalogo.canciones]
    km = ia.KMeans(k=4).entrenar(puntos)
    assert len(set(km.etiquetas)) == 4 and km.iter_usadas < 100
    assert km.inercia < ia.KMeans(k=1).entrenar(puntos).inercia


def test_agente_refuerzo_aprende_preferencia():
    agente = ia.AgenteRecomendador(ia.FAMILIAS, epsilon=0.1, semilla=1)
    gusto = {f: 0.2 for f in ia.FAMILIAS} | {"Soul/Funk/Disco": 0.9}
    rng = random.Random(5)
    for _ in range(600):
        accion = agente.elegir()
        agente.aprender(accion, 1.0 if rng.random() < gusto[accion] else 0.0)
    assert max(agente.valor, key=agente.valor.get) == "Soul/Funk/Disco"
    assert agente.veces["Soul/Funk/Disco"] > 300
