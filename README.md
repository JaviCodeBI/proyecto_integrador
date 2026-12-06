# Proyecto Integrador — Reproductor de música en Python

* **Etapa 1:** catálogo limpio a partir de `Songs.csv`, base SQLite, estructuras de datos y algoritmos
  implementados desde cero, y una aplicación de consola con 8 casos de uso.
* **Etapa 2:** reproductor con interfaz gráfica (**tkinter + tkinter.filedialog + pygame.mixer + os**) y
  algoritmos de Inteligencia Artificial (KNN, BFS/A*, árbol de decisión, Bayes ingenuo, K-means,
  aprendizaje por refuerzo) aplicados al catálogo.

## Estructura

```
proyecto_integrador/
├── main.py                         # python main.py (GUI) · --consola · --demo
├── requirements.txt
├── musica_demo/                    # 6 pistas sintetizadas (.wav/.mp3/.ogg) para probar
├── herramientas/generar_audios_demo.py   # vuelve a crear musica_demo/
├── data/
│   ├── Songs.csv                   # archivo original (sin modificar)
│   ├── generos_artistas.csv        # tabla auxiliar: género de cada artista (editable)
│   ├── catalogo_limpio.csv         # salida de la limpieza (150 canciones)
│   └── musica.db                   # base SQLite (se crea sola si no existe)
├── notebooks/
│   ├── 01_limpieza_datos.ipynb     # incisos a–e + validación (evidencias)
│   ├── 02_base_datos_y_busqueda.ipynb   # incisos f, g, h (evidencias)
│   └── 03_algoritmos_ia.ipynb      # Etapa 2: secciones 2.1, 2.2 y 2.3
├── docs/
│   ├── modelo_datos.png            # diagrama entidad-relación (inciso f)
│   ├── modelo_datos.dot            # fuente Graphviz del diagrama
│   └── guia_github_y_video.md      # Etapa 2: incisos i, j, k
├── src/reproductor/
│   ├── estructuras.py              # Pila, Cola, ListaEnlazada, ArbolBinarioBusqueda
│   ├── algoritmos.py               # Quicksort, búsqueda binaria, Levenshtein
│   ├── catalogo.py                 # Cancion + Catalogo (arreglo e índices)
│   ├── busqueda.py                 # inciso h: búsqueda avanzada
│   ├── base_datos.py               # inciso g: DDL de las 7 tablas, carga del catálogo
│   ├── servicio.py                 # los 8 casos de uso
│   ├── app.py                      # menús recursivos de consola
│   ├── demo.py                     # recorrido automático de los 8 casos de uso
│   ├── gui.py                      # Etapa 2: reproductor gráfico (MotorAudio + ReproductorGUI)
│   └── ia.py                       # Etapa 2: algoritmos de IA
└── tests/                          # 33 pruebas (pytest)
```

## Cómo ejecutarlo

Requiere Python 3.10 o superior. En Windows y macOS, tkinter viene con el instalador de python.org;
en Linux puede requerir `sudo apt install python3-tk`. **pygame no viene preinstalado.**

```bash
pip install -r requirements.txt
python main.py                 # Etapa 2: reproductor gráfico (abre musica_demo/ al iniciar)
python main.py --consola       # Etapa 1: menú de consola
python main.py --demo          # Etapa 1: los 8 casos de uso sin interacción
python -m pytest -q            # pruebas
jupyter notebook notebooks/    # cuadernos de limpieza, base de datos e IA
```

Usuarios de prueba: `ana@demo.mx / Ana2026!`, `bruno@demo.mx / Bruno2026!`, `carla@demo.mx / Carla2026!`.
Para reconstruir la base desde cero, borra `data/musica.db` (o ejecuta el cuaderno 02).

## Requisitos de la etapa → dónde se cumplen

| Elemento | Tema obligatorio | Implementación |
|---|---|---|
| Catálogo inicial | Arreglos | `Catalogo.canciones` (arreglo dinámico, acceso O(1)) |
| Historial | Pilas | `Pila` con nodos, capacidad 50; "anterior" desapila |
| Cola de reproducción | Colas | `Cola` FIFO con punteros frente/final |
| Listas de reproducción | Listas enlazadas | `ListaEnlazada`: agregar, insertar, quitar, mover; persistida en `lista_pista` |
| Menús o recorridos | Recursividad | `menu()` se llama a sí mismo; recorridos recursivos de lista y árbol; Quicksort y búsqueda binaria recursivos |
| Búsquedas | Árbol binario | `ArbolBinarioBusqueda` balanceado por título; búsqueda por prefijo con poda |
| Buscar canciones | Búsqueda binaria | `busqueda_binaria` sobre el arreglo ordenado por título (≤ 8 comparaciones para 150) |
| Ordenamiento | Quicksort | Mediana de tres + partición de tres vías; por título, artista, año, género, racha, posición |

| Caso de uso | Método en `servicio.py` |
|---|---|
| 1. Registrar canciones | `registrar_cancion` (valida y evita duplicados) |
| 2. Buscar canciones | `buscar_titulo`, `buscar_inicio` |
| 3. Crear listas | `crear_lista`, `agregar_a_lista`, `quitar_de_lista`, `mover_en_lista`, `eliminar_lista` |
| 4. Reproducir | `encolar`, `encolar_lista`, `siguiente`, `reproducir_ahora` (reproducción simulada) |
| 5. Historial | `ver_historial`, `anterior` |
| 6. Favoritos | `alternar_favorito`, `favoritos` |
| 7. Ordenamiento | `ordenar` |
| 8. Búsqueda eficiente | `busqueda_avanzada` |

## Decisiones de limpieza (resumen)

* 500 filas → **150 canciones**: 350 duplicados exactos eliminados.
* Dos registros corruptos por un error de separación en las comas del nombre del grupo:
  `Stills and Nash` / `Crosby` → *Suite: Judy Blue Eyes* (Crosby, Stills and Nash) y
  `Stills` / `Crosby` → *Ohio* (Crosby, Stills, Nash and Young), confirmados con la descripción original.
* `RACHA` se dividió con `;` en RACHA (semanas) y POSICIÓN; las variantes de "no entró en lista" se
  unificaron en `ESTADO_LISTA`. Las canciones fuera de lista tienen RACHA = 0 y POSICIÓN nula a propósito.
* Nulo de *Candle in the Wind* → "No fue sencillo" (el sencillo de 1973 se canceló en EE. UU., según la descripción).
* `LANZAMIENTO` → AÑO (4 dígitos), MES, SELLO; `APARECE_EN` → ALBUM, SELLO_ALBUM.
* Se restauraron apóstrofos perdidos en 20 títulos y se unificaron artistas/álbumes escritos de dos formas.

## Datos que no venían en el CSV

* **Género del artista**: asignado en `data/generos_artistas.csv`. Conviene revisarlo.
* **Duración de las pistas**: queda nula para el catálogo original. Las canciones nuevas sí pueden registrarla.
* **Ruta del archivo**: se genera como `musica/<artista>/<titulo>.mp3`. La reproducción es simulada.
* **Fecha de lanzamiento del álbum**: se aproxima con la fecha del sencillo (día 01).

## Etapa 2 · Reproductor gráfico → dónde se cumple cada inciso

| Inciso | Implementación en `src/reproductor/gui.py` |
|---|---|
| a, b) Bibliotecas e importaciones | `import os`, `import tkinter as tk`, `from tkinter import filedialog`, `from pygame import mixer` |
| c) Reproducir / pausar / detener | `MotorAudio.reproducir` (continúa si estaba en pausa), `pausar`, `detener` (vuelve al inicio) |
| c) Adelantar / retroceder | `siguiente` y `anterior` (lista circular; "anterior" reinicia la canción si pasaron más de 3 s) |
| c) Avanzar / devolver | `mover(±10)` y arrastrar la barra de progreso (`ir_a`) |
| d) Título actual | Panel "Reproduciendo ahora" (título limpio y nombre del archivo) |
| e) Cargar carpeta | Botón **Abrir carpeta…** → `filedialog.askdirectory` → `os.listdir` filtrando .mp3/.wav/.ogg |
| f) Botones y lista | ⏮ ⏪ ▶ ⏸ ⏹ ⏩ ⏭ y `Listbox` con barra de desplazamiento; doble clic reproduce |
| g) Volumen | Deslizador 0–100 % → `mixer.music.set_volume` |
| h) Tiempo y duración | `00:05 / 00:16` y barra de progreso, actualizados cada 250 ms; duración con mutagen o `mixer.Sound` |
| Extras | Paso automático a la siguiente canción, filtro de la lista, historial (pila), atajos (espacio, ←, →, Ctrl+O), datos del catálogo y canciones similares (KNN) si el archivo coincide con una canción del catálogo |

La lista de reproducción usa la `ListaEnlazada` y el historial la `Pila` de la Etapa 1.

## Etapa 2 · Algoritmos de IA (`src/reproductor/ia.py`, cuaderno 03)

| Sección | Algoritmo | Resultado con el catálogo |
|---|---|---|
| 2.1 | KNN | Canciones similares (panel del reproductor) |
| 2.1 | BFS, Costo uniforme (no informadas) y A* (informada) | Transición entre dos canciones: A* obtiene el costo óptimo expandiendo ~30-50 % menos nodos |
| 2.2 | Árbol de decisión ID3 | ¿Top 10? 71 % de exactitud en prueba frente a 56 % de línea base |
| 2.2 | Bayes ingenuo | Familia de género por créditos: 66 % frente a 41 % de línea base |
| 2.2 | K-means (k-means++) | 4 perfiles: clásicos 60s, fuera de lista, éxitos 80s-2000s, éxitos de larga duración |
| 2.3 | ε-greedy (refuerzo) | Aprende la preferencia simulada: 81 % de escuchas completas frente a 30 % al azar |

Con solo 150 canciones, las exactitudes son orientativas: el objetivo es mostrar cómo funciona cada algoritmo.

## Etapa 2 · Video y GitHub
Consulta `docs/guia_github_y_video.md`: pasos para publicar el repositorio y un guion de 5 minutos.
