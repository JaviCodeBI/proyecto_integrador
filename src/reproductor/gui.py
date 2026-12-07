"""
Etapa 2 · Reproductor de música con interfaz gráfica.

Bibliotecas requeridas (inciso a / b):
    * tkinter / tkinter.filedialog -> interfaz gráfica y diálogo para elegir la carpeta de música
    * pygame.mixer                 -> cargar y reproducir el audio. en este caso utilizamos pygame-ce por la version de python (3.14.0) que se tiene instalada y aún no hay una verisión oficial. 
    * os                           -> listar los archivos de audio de la carpeta elegida

Ejecutar:   python main.py --gui        (o:  python -m reproductor.gui  con PYTHONPATH=src)
"""
from __future__ import annotations

#  b) importaciones
import os                                        # recorrer carpetas y armar rutas
import tkinter as tk                             # ventana y controles
from tkinter import filedialog                   # diálogo "Abrir carpeta"
from tkinter import messagebox, ttk              # mensajes y controles con estilo

from pygame import mixer                         # reproducción de audio

from .estructuras import ListaEnlazada, Pila     # estructuras de la Etapa 1

try:                                             # opcional: lee la duración sin decodificar el archivo
    from mutagen import File as LeerMetadatos
except ImportError:                              # pragma: no cover
    LeerMetadatos = None

EXTENSIONES = (".mp3", ".wav", ".ogg")
SALTO_SEGUNDOS = 10


def formato_tiempo(segundos: float | None) -> str:
    if segundos is None:
        return "--:--"
    segundos = max(0, int(segundos))
    return f"{segundos // 60:02d}:{segundos % 60:02d}"


def titulo_desde_archivo(ruta: str) -> str:
    """'03 - Lluvia de Campanas.ogg' -> 'Lluvia de Campanas'."""
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    partes = nombre.split(" - ", 1)
    if len(partes) == 2 and partes[0].strip().isdigit():
        return partes[1].strip()
    return nombre


# ============================================================================
# Lógica del reproductor (independiente de la ventana: se puede probar sin pantalla)
# ============================================================================
class MotorAudio:
    """Estados: 'detenido' | 'reproduciendo' | 'pausado'."""

    def __init__(self):
        if not mixer.get_init():
            mixer.init()
        self.lista = ListaEnlazada("Carpeta")     # e) lista de reproducción
        self.historial = Pila(capacidad=50)       # canciones escuchadas
        self.carpeta = ""
        self.indice = -1                          # canción seleccionada
        self.estado = "detenido"
        self.desplazamiento = 0.0                 # segundo desde el que arrancó play()
        self.volumen = 0.7
        self._duraciones: dict[str, float | None] = {}
        mixer.music.set_volume(self.volumen)

    # ---------------------------------------------------------- e) cargar carpeta
    def cargar_carpeta(self, carpeta: str) -> int:
        """Usa os para listar los archivos de audio de la carpeta (orden alfabético)."""
        archivos = sorted(
            os.path.join(carpeta, f) for f in os.listdir(carpeta)
            if f.lower().endswith(EXTENSIONES) and os.path.isfile(os.path.join(carpeta, f))
        )
        self.detener()
        self.lista = ListaEnlazada(os.path.basename(carpeta))
        for ruta in archivos:
            self.lista.agregar(ruta)
        self.carpeta = carpeta
        self.indice = 0 if archivos else -1
        return len(archivos)

    @property
    def ruta_actual(self) -> str | None:
        return self.lista.obtener(self.indice) if 0 <= self.indice < len(self.lista) else None

    @property
    def titulo_actual(self) -> str:                      # d) título de la canción
        return titulo_desde_archivo(self.ruta_actual) if self.ruta_actual else "Ninguna canción seleccionada"

    def duracion(self, ruta: str | None = None) -> float | None:
        """h) Duración total en segundos (se calcula una vez y se guarda)."""
        ruta = ruta or self.ruta_actual
        if not ruta:
            return None
        if ruta not in self._duraciones:
            valor = None
            try:
                if LeerMetadatos:
                    meta = LeerMetadatos(ruta)
                    valor = meta.info.length if meta and meta.info else None
                if valor is None:
                    valor = mixer.Sound(ruta).get_length()
            except Exception:
                valor = None
            self._duraciones[ruta] = valor
        return self._duraciones[ruta]

    def posicion(self) -> float:
        """h) Segundos reproducidos de la canción actual."""
        if self.estado == "detenido":
            return 0.0
        ms = mixer.music.get_pos()
        return self.desplazamiento + (ms / 1000 if ms > 0 else 0)

    # ---------------------------------------------------------- c) funciones
    def seleccionar(self, indice: int) -> None:
        if not 0 <= indice < len(self.lista):
            raise IndexError("Índice fuera de la lista")
        if indice != self.indice:
            self.detener()
        self.indice = indice

    def reproducir(self, desde: float = 0.0) -> None:
        """Inicia la canción seleccionada o continúa desde donde se pausó."""
        if self.ruta_actual is None:
            raise RuntimeError("No hay canciones cargadas")
        if self.estado == "pausado" and desde == 0.0:
            mixer.music.unpause()
        else:
            mixer.music.load(self.ruta_actual)
            mixer.music.play(start=desde)
            self.desplazamiento = desde
            if desde == 0.0:
                self.historial.apilar(self.ruta_actual)
        self.estado = "reproduciendo"

    def pausar(self) -> None:
        if self.estado == "reproduciendo":
            mixer.music.pause()
            self.estado = "pausado"

    def alternar(self) -> None:
        self.pausar() if self.estado == "reproduciendo" else self.reproducir()

    def detener(self) -> None:
        """Detiene y vuelve al principio de la canción."""
        mixer.music.stop()
        self.estado = "detenido"
        self.desplazamiento = 0.0

    def siguiente(self) -> None:
        """Adelantar: salta a la siguiente canción (al final vuelve a la primera)."""
        if len(self.lista):
            self.seleccionar((self.indice + 1) % len(self.lista))
            self.reproducir()

    def anterior(self) -> None:
        """Retroceder: si ya pasaron más de 3 s reinicia la canción; si no, va a la anterior."""
        if not len(self.lista):
            return
        if self.posicion() > 3:
            self.detener()
        else:
            self.seleccionar((self.indice - 1) % len(self.lista))
        self.reproducir()

    def mover(self, segundos: float) -> None:
        """Avanzar / devolver N segundos dentro de la canción actual."""
        if self.estado == "detenido":
            return
        total = self.duracion() or float("inf")
        destino = min(max(0.0, self.posicion() + segundos), max(0.0, total - 0.5))
        self.ir_a(destino)

    def ir_a(self, segundo: float) -> None:
        pausado = self.estado == "pausado"
        mixer.music.play(start=segundo)
        self.desplazamiento = segundo
        self.estado = "reproduciendo"
        if pausado:
            self.pausar()

    def fijar_volumen(self, valor: float) -> None:      # g) 0.0 – 1.0
        self.volumen = min(max(valor, 0.0), 1.0)
        mixer.music.set_volume(self.volumen)

    def termino(self) -> bool:
        """True cuando la canción llegó a su fin por sí sola."""
        return self.estado == "reproduciendo" and not mixer.music.get_busy()


# ============================================================================
# Interfaz gráfica
# ============================================================================
COLORES = {"fondo": "#14181f", "panel": "#1d232d", "texto": "#e8ecf1", "tenue": "#8b96a5",
           "acento": "#1db954", "lista": "#232a35", "sel": "#2f6f4f"}


class ReproductorGUI:
    def __init__(self, raiz: tk.Tk, carpeta_inicial: str | None = None):
        self.raiz = raiz
        self.motor = MotorAudio()
        self.arrastrando = False
        self.catalogo = self.similitud = None
        self._configurar_ventana()
        self._crear_controles()
        self._atajos()
        if carpeta_inicial and os.path.isdir(carpeta_inicial):
            self._cargar(carpeta_inicial)
        self._actualizar()                                   # bucle de refresco (h)

    # ------------------------------------------------------------ construcción
    def _configurar_ventana(self) -> None:
        self.raiz.title("Reproductor de Música · Proyecto Integrador")
        self.raiz.geometry("900x600")
        self.raiz.minsize(760, 520)
        self.raiz.configure(bg=COLORES["fondo"])
        estilo = ttk.Style(self.raiz)
        estilo.theme_use("clam")
        estilo.configure(".", background=COLORES["fondo"], foreground=COLORES["texto"], font=("Arial", 10))
        estilo.configure("Panel.TFrame", background=COLORES["panel"])
        estilo.configure("Panel.TLabel", background=COLORES["panel"], foreground=COLORES["texto"])
        estilo.configure("Tenue.TLabel", background=COLORES["panel"], foreground=COLORES["tenue"])
        estilo.configure("Titulo.TLabel", background=COLORES["panel"], foreground=COLORES["texto"],
                         font=("Arial", 17, "bold"))
        estilo.configure("Control.TButton", font=("Arial", 15), padding=(10, 6),
                         background=COLORES["lista"], foreground=COLORES["texto"], borderwidth=0)
        estilo.map("Control.TButton", background=[("active", COLORES["sel"])])
        estilo.configure("Play.TButton", font=("Arial", 15, "bold"), padding=(14, 6),
                         background=COLORES["acento"], foreground="#0b0f14", borderwidth=0)
        estilo.map("Play.TButton", background=[("active", "#25d865")])
        plano = dict(bordercolor=COLORES["fondo"], lightcolor=COLORES["lista"], darkcolor=COLORES["lista"])
        estilo.configure("Abrir.TButton", padding=(10, 5), background=COLORES["lista"], foreground=COLORES["texto"], **plano)
        estilo.map("Abrir.TButton", background=[("active", COLORES["sel"])])
        estilo.configure("Horizontal.TScale", background=COLORES["tenue"], troughcolor=COLORES["lista"], **plano)
        estilo.configure("Vertical.TScrollbar", background=COLORES["lista"], troughcolor=COLORES["panel"],
                         arrowcolor=COLORES["tenue"], **plano)
        for nombre in ("Control.TButton", "Play.TButton"):
            estilo.configure(nombre, bordercolor=COLORES["fondo"], lightcolor=COLORES["fondo"], darkcolor=COLORES["fondo"])

    def _crear_controles(self) -> None:
        # --- barra superior: abrir carpeta + filtro
        barra = ttk.Frame(self.raiz, padding=(12, 10, 12, 6))
        barra.pack(fill="x")
        ttk.Button(barra, text="Abrir carpeta…", style="Abrir.TButton",
                   command=self.abrir_carpeta).pack(side="left")
        self.lbl_carpeta = ttk.Label(barra, text="Ninguna carpeta cargada", foreground=COLORES["tenue"])
        self.lbl_carpeta.pack(side="left", padx=10)
        self.filtro = tk.StringVar()
        self.filtro.trace_add("write", lambda *_: self._llenar_lista())
        entrada = tk.Entry(barra, textvariable=self.filtro, width=22, bg=COLORES["lista"], fg=COLORES["texto"],
                           insertbackground=COLORES["texto"], relief="flat", font=("Arial", 10))
        entrada.pack(side="right", ipady=4)
        ttk.Label(barra, text="Filtrar:").pack(side="right", padx=6)

        cuerpo = ttk.Frame(self.raiz, padding=(12, 0, 12, 0))
        cuerpo.pack(fill="both", expand=True)

        # --- f) lista de reproducción (izquierda)
        izq = ttk.Frame(cuerpo, style="Panel.TFrame", padding=8)
        izq.pack(side="left", fill="both", expand=True)
        ttk.Label(izq, text="Lista de reproducción", style="Tenue.TLabel").pack(anchor="w")
        marco = ttk.Frame(izq, style="Panel.TFrame")
        marco.pack(fill="both", expand=True, pady=(4, 0))
        self.listbox = tk.Listbox(marco, bg=COLORES["lista"], fg=COLORES["texto"], font=("Arial", 11),
                                  selectbackground=COLORES["sel"], selectforeground="white",
                                  activestyle="none", relief="flat", highlightthickness=0, borderwidth=0)
        barra_scroll = ttk.Scrollbar(marco, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=barra_scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        barra_scroll.pack(side="right", fill="y")
        self.listbox.bind("<Double-Button-1>", lambda _e: self._reproducir_seleccion())
        self.listbox.bind("<Return>", lambda _e: self._reproducir_seleccion())
        self.indices_visibles: list[int] = []

        # --- d) panel "reproduciendo ahora" (derecha)
        der = ttk.Frame(cuerpo, style="Panel.TFrame", padding=14, width=330)
        der.pack(side="right", fill="y", padx=(10, 0))
        der.pack_propagate(False)
        ttk.Label(der, text="REPRODUCIENDO AHORA", style="Tenue.TLabel").pack(anchor="w")
        self.lbl_titulo = ttk.Label(der, text="Ninguna canción seleccionada", style="Titulo.TLabel",
                                    wraplength=300, justify="left")
        self.lbl_titulo.pack(anchor="w", pady=(6, 2))
        self.lbl_archivo = ttk.Label(der, text="", style="Tenue.TLabel", wraplength=300)
        self.lbl_archivo.pack(anchor="w")
        self.lbl_estado = ttk.Label(der, text="⏹  Detenido", style="Panel.TLabel", font=("Arial", 11, "bold"))
        self.lbl_estado.pack(anchor="w", pady=(10, 4))
        self.lbl_info = ttk.Label(der, text="", style="Panel.TLabel", wraplength=300, justify="left")
        self.lbl_info.pack(anchor="w", pady=(8, 0))
        ttk.Label(der, text="Historial (pila)", style="Tenue.TLabel").pack(anchor="w", pady=(14, 2))
        self.lbl_historial = ttk.Label(der, text="—", style="Panel.TLabel", wraplength=300, justify="left")
        self.lbl_historial.pack(anchor="w")

        # --- h) progreso: tiempo transcurrido / barra / duración total
        prog = ttk.Frame(self.raiz, padding=(12, 10, 12, 0))
        prog.pack(fill="x")
        self.lbl_tiempo = ttk.Label(prog, text="00:00", width=6)
        self.lbl_tiempo.pack(side="left")
        self.progreso = tk.DoubleVar()
        self.barra = ttk.Scale(prog, from_=0, to=100, orient="horizontal", variable=self.progreso)
        self.barra.pack(side="left", fill="x", expand=True, padx=8)
        self.barra.bind("<ButtonPress-1>", lambda _e: setattr(self, "arrastrando", True))
        self.barra.bind("<ButtonRelease-1>", self._soltar_barra)
        self.lbl_total = ttk.Label(prog, text="--:--", width=6)
        self.lbl_total.pack(side="left")

        # --- f) botones de control + g) volumen
        ctrl = ttk.Frame(self.raiz, padding=(12, 8, 12, 4))
        ctrl.pack(fill="x")
        botones = [
            ("⏮", "Anterior (retroceder)", self.anterior, "Control.TButton"),
            ("⏪", f"Devolver {SALTO_SEGUNDOS} s", lambda: self._accion(self.motor.mover, -SALTO_SEGUNDOS), "Control.TButton"),
            ("▶", "Reproducir", self.reproducir, "Play.TButton"),
            ("⏸", "Pausa", lambda: self._accion(self.motor.pausar), "Control.TButton"),
            ("⏹", "Detener", lambda: self._accion(self.motor.detener), "Control.TButton"),
            ("⏩", f"Avanzar {SALTO_SEGUNDOS} s", lambda: self._accion(self.motor.mover, SALTO_SEGUNDOS), "Control.TButton"),
            ("⏭", "Siguiente (adelantar)", self.siguiente, "Control.TButton"),
        ]
        self.tooltip = ttk.Label(self.raiz, text="", foreground=COLORES["tenue"], padding=(12, 0))
        for simbolo, ayuda, comando, estilo in botones:
            b = ttk.Button(ctrl, text=simbolo, style=estilo, command=comando, width=3)
            b.pack(side="left", padx=3)
            b.bind("<Enter>", lambda _e, t=ayuda: self.tooltip.configure(text=t))
            b.bind("<Leave>", lambda _e: self.tooltip.configure(text=""))

        vol = ttk.Frame(ctrl)
        vol.pack(side="right")
        ttk.Label(vol, text="Volumen").pack(side="left", padx=(0, 6))
        self.volumen = tk.IntVar(value=int(self.motor.volumen * 100))
        ttk.Scale(vol, from_=0, to=100, orient="horizontal", length=150, variable=self.volumen,
                  command=self._cambiar_volumen).pack(side="left")
        self.lbl_volumen = ttk.Label(vol, text=f"{self.volumen.get()} %", width=5)
        self.lbl_volumen.pack(side="left", padx=4)
        self.tooltip.pack(fill="x")

        # --- barra de estado
        self.lbl_status = ttk.Label(self.raiz, text="Abre una carpeta con archivos .mp3, .wav u .ogg",
                                    foreground=COLORES["tenue"], padding=(12, 2, 12, 8))
        self.lbl_status.pack(fill="x")

    def _atajos(self) -> None:
        self.raiz.bind("<space>", lambda _e: self._accion(self.motor.alternar))
        self.raiz.bind("<Left>", lambda _e: self._accion(self.motor.mover, -SALTO_SEGUNDOS))
        self.raiz.bind("<Right>", lambda _e: self._accion(self.motor.mover, SALTO_SEGUNDOS))
        self.raiz.bind("<Control-o>", lambda _e: self.abrir_carpeta())
        self.raiz.protocol("WM_DELETE_WINDOW", self.cerrar)

    # ------------------------------------------------------------ acciones
    def _accion(self, funcion, *args) -> None:
        try:
            funcion(*args)
        except Exception as e:                       # p. ej. formato no soportado
            messagebox.showerror("Reproductor", str(e))
        self._refrescar_cancion()

    def abrir_carpeta(self) -> None:
        carpeta = filedialog.askdirectory(title="Selecciona la carpeta con tu música",
                                          initialdir=self.motor.carpeta or os.getcwd())
        if carpeta:
            self._cargar(carpeta)

    def _cargar(self, carpeta: str) -> None:
        n = self.motor.cargar_carpeta(carpeta)
        self.lbl_carpeta.configure(text=carpeta)
        self.filtro.set("")
        self._llenar_lista()
        self.lbl_status.configure(text=f"{n} canciones cargadas desde «{os.path.basename(carpeta)}»"
                                  if n else "La carpeta no contiene archivos .mp3, .wav u .ogg")
        self._refrescar_cancion()

    def _llenar_lista(self) -> None:
        texto = self.filtro.get().lower().strip()
        self.listbox.delete(0, "end")
        self.indices_visibles = []
        for i, ruta in enumerate(self.motor.lista):
            nombre = os.path.basename(ruta)
            if texto in nombre.lower():
                self.indices_visibles.append(i)
                self.listbox.insert("end", f"  {nombre}")
        self._marcar_actual()

    def _marcar_actual(self) -> None:
        self.listbox.selection_clear(0, "end")
        if self.motor.indice in self.indices_visibles:
            fila = self.indices_visibles.index(self.motor.indice)
            self.listbox.selection_set(fila)
            self.listbox.see(fila)

    def _indice_seleccionado(self) -> int | None:
        sel = self.listbox.curselection()
        return self.indices_visibles[sel[0]] if sel else None

    def _reproducir_seleccion(self) -> None:
        i = self._indice_seleccionado()
        if i is not None:
            self.motor.seleccionar(i)
            self.motor.detener()
            self._accion(self.motor.reproducir)

    def reproducir(self) -> None:
        i = self._indice_seleccionado()
        if i is not None and i != self.motor.indice:          # el usuario eligió otra canción
            self.motor.seleccionar(i)
        self._accion(self.motor.reproducir)

    def siguiente(self) -> None:
        self._accion(self.motor.siguiente)

    def anterior(self) -> None:
        self._accion(self.motor.anterior)

    def _cambiar_volumen(self, _valor=None) -> None:
        self.motor.fijar_volumen(self.volumen.get() / 100)
        self.lbl_volumen.configure(text=f"{self.volumen.get()} %")

    def _soltar_barra(self, _evento) -> None:
        self.arrastrando = False
        total = self.motor.duracion()
        if total and self.motor.estado != "detenido":
            self._accion(self.motor.ir_a, self.progreso.get() / 100 * total)

    # ------------------------------------------------------------ refresco
    def _refrescar_cancion(self) -> None:
        m = self.motor
        self.lbl_titulo.configure(text=m.titulo_actual)
        self.lbl_archivo.configure(text=os.path.basename(m.ruta_actual) if m.ruta_actual else "")
        self.lbl_total.configure(text=formato_tiempo(m.duracion()))
        iconos = {"reproduciendo": "▶  Reproduciendo", "pausado": "⏸  En pausa", "detenido": "⏹  Detenido"}
        self.lbl_estado.configure(text=iconos[m.estado],
                                  foreground=COLORES["acento"] if m.estado == "reproduciendo" else COLORES["texto"])
        recientes = [titulo_desde_archivo(r) for r in list(m.historial)[:5]]
        self.lbl_historial.configure(text="\n".join(f"{i}. {t}" for i, t in enumerate(recientes, 1)) or "—")
        self.lbl_info.configure(text=self._info_catalogo())
        self._marcar_actual()

    def _info_catalogo(self) -> str:
        """Si el archivo coincide con una canción del catálogo (Etapa 1), muestra sus datos
        y 3 canciones similares encontradas con KNN (Etapa 2, sección 2.1)."""
        if not self.motor.ruta_actual:
            return ""
        try:
            if self.catalogo is None:
                from .base_datos import inicializar
                from .catalogo import Catalogo
                from .ia import Similitud
                self.catalogo = Catalogo.desde_bd(inicializar())
                self.similitud = Similitud(self.catalogo.canciones)
            encontradas, _ = self.catalogo.buscar_titulo_binaria(self.motor.titulo_actual)
        except Exception:
            return ""
        if not encontradas:
            return "No está en el catálogo"
        c = encontradas[0]
        similares = "\n".join(f"  • {s.titulo} — {s.artista}" for s, _ in self.similitud.similares(c.id, 3))
        return f"{c.artista} · {c.anio} · {c.genero}\nÁlbum: {c.album}\n\nSimilares (KNN):\n{similares}"

    def _actualizar(self) -> None:
        """Se ejecuta cada 250 ms: avanza la barra, muestra los tiempos y pasa a la siguiente al terminar."""
        m = self.motor
        if m.termino():
            self.siguiente() if len(m.lista) > 1 else self._accion(m.detener)
        total, actual = m.duracion(), m.posicion()
        self.lbl_tiempo.configure(text=formato_tiempo(actual))
        if not self.arrastrando:
            self.progreso.set(min(100.0, actual / total * 100) if total else 0)
        self._id_refresco = self.raiz.after(250, self._actualizar)

    def cerrar(self) -> None:
        self.raiz.after_cancel(self._id_refresco)
        mixer.music.stop()
        mixer.quit()
        self.raiz.destroy()


def main(carpeta: str | None = None) -> None:
    raiz = tk.Tk()
    if carpeta is None:
        demo = os.path.join(os.path.dirname(__file__), "..", "..", "musica_demo")
        carpeta = os.path.abspath(demo) if os.path.isdir(demo) else None
    ReproductorGUI(raiz, carpeta)
    raiz.mainloop()


if __name__ == "__main__":
    main()
