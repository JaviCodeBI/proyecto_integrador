"""
Base de datos de la aplicación (SQLite).

Modelo de datos (inciso f) y creación de tablas con sus relaciones (inciso g):

    usuarios ──< listas_reproduccion ──< lista_pista >── pistas >── albumes >── artistas
        │                                                                          │
        └──────────────────────────< seguidores >──────────────────────────────────┘

Cada tabla tiene su propia sentencia DDL para poder mostrarla (y capturarla) por separado.
"""
from __future__ import annotations

import csv
import hashlib
import os
import re
import sqlite3
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RUTA_BD = RAIZ / "data" / "musica.db"
RUTA_CATALOGO = RAIZ / "data" / "catalogo_limpio.csv"

# ---------------------------------------------------------------------------
# DDL de cada tabla
# ---------------------------------------------------------------------------

DDL_USUARIOS = """
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario        INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre            TEXT    NOT NULL,
    correo            TEXT    NOT NULL UNIQUE
                              CHECK (correo LIKE '%_@_%._%'),
    contrasena_hash   TEXT    NOT NULL,          -- nunca se guarda la contraseña en claro
    fecha_nacimiento  DATE    NOT NULL,
    fecha_registro    TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

DDL_ARTISTAS = """
CREATE TABLE IF NOT EXISTS artistas (
    id_artista  INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre      TEXT NOT NULL UNIQUE,
    genero      TEXT NOT NULL
);
"""

DDL_ALBUMES = """
CREATE TABLE IF NOT EXISTS albumes (
    id_album           INTEGER PRIMARY KEY AUTOINCREMENT,
    id_artista         INTEGER NOT NULL,
    nombre             TEXT    NOT NULL,
    sello              TEXT,
    fecha_lanzamiento  DATE,
    UNIQUE (id_artista, nombre),
    FOREIGN KEY (id_artista) REFERENCES artistas (id_artista)
        ON UPDATE CASCADE ON DELETE CASCADE
);
"""

DDL_PISTAS = """
CREATE TABLE IF NOT EXISTS pistas (
    id_pista       INTEGER PRIMARY KEY AUTOINCREMENT,
    id_album       INTEGER NOT NULL,
    nombre         TEXT    NOT NULL,
    duracion       INTEGER CHECK (duracion IS NULL OR duracion > 0),   -- segundos
    ruta           TEXT    NOT NULL UNIQUE,
    compositores   TEXT,
    productor      TEXT,
    anio           INTEGER,
    mes            INTEGER CHECK (mes IS NULL OR mes BETWEEN 1 AND 12),
    racha_semanas  INTEGER NOT NULL DEFAULT 0 CHECK (racha_semanas >= 0),
    posicion_max   INTEGER CHECK (posicion_max IS NULL OR posicion_max BETWEEN 1 AND 100),
    estado_lista   TEXT    NOT NULL,
    FOREIGN KEY (id_album) REFERENCES albumes (id_album)
        ON UPDATE CASCADE ON DELETE CASCADE
);
"""

DDL_LISTAS = """
CREATE TABLE IF NOT EXISTS listas_reproduccion (
    id_lista        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario      INTEGER NOT NULL,
    nombre          TEXT    NOT NULL,
    es_favoritos    INTEGER NOT NULL DEFAULT 0 CHECK (es_favoritos IN (0, 1)),
    fecha_creacion  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (id_usuario, nombre),
    FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario)
        ON UPDATE CASCADE ON DELETE CASCADE
);
"""

DDL_LISTA_PISTA = """
CREATE TABLE IF NOT EXISTS lista_pista (
    id_lista  INTEGER NOT NULL,
    id_pista  INTEGER NOT NULL,
    orden     INTEGER NOT NULL CHECK (orden >= 1),
    PRIMARY KEY (id_lista, id_pista),
    FOREIGN KEY (id_lista) REFERENCES listas_reproduccion (id_lista)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (id_pista) REFERENCES pistas (id_pista)
        ON UPDATE CASCADE ON DELETE CASCADE
);
"""

DDL_SEGUIDORES = """
CREATE TABLE IF NOT EXISTS seguidores (
    id_usuario  INTEGER NOT NULL,
    id_artista  INTEGER NOT NULL,
    desde       TEXT    NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (id_usuario, id_artista),           -- relación muchos a muchos
    FOREIGN KEY (id_usuario) REFERENCES usuarios (id_usuario)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (id_artista) REFERENCES artistas (id_artista)
        ON UPDATE CASCADE ON DELETE CASCADE
);
"""

DDL_INDICES = """
CREATE INDEX IF NOT EXISTS ix_pistas_nombre   ON pistas (nombre);
CREATE INDEX IF NOT EXISTS ix_pistas_album    ON pistas (id_album);
CREATE INDEX IF NOT EXISTS ix_albumes_artista ON albumes (id_artista);
CREATE INDEX IF NOT EXISTS ix_lista_pista_ord ON lista_pista (id_lista, orden);
"""

TABLAS = {
    "usuarios": DDL_USUARIOS,
    "artistas": DDL_ARTISTAS,
    "albumes": DDL_ALBUMES,
    "pistas": DDL_PISTAS,
    "listas_reproduccion": DDL_LISTAS,
    "lista_pista": DDL_LISTA_PISTA,
    "seguidores": DDL_SEGUIDORES,
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def conectar(ruta: str | Path = RUTA_BD) -> sqlite3.Connection:
    """Abre la conexión con integridad referencial activada (SQLite la trae apagada)."""
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON;")
    return con


def crear_tabla(con: sqlite3.Connection, nombre: str) -> None:
    con.executescript(TABLAS[nombre])


def crear_esquema(con: sqlite3.Connection) -> None:
    """Crea las 7 tablas en orden de dependencia (padres antes que hijas) e índices."""
    for nombre in TABLAS:
        crear_tabla(con, nombre)
    con.executescript(DDL_INDICES)
    con.commit()


def hash_contrasena(contrasena: str, sal: bytes | None = None) -> str:
    """PBKDF2-SHA256 con sal aleatoria. Formato: sal_hex$hash_hex."""
    sal = sal or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", contrasena.encode(), sal, 100_000)
    return f"{sal.hex()}${h.hex()}"


def verificar_contrasena(contrasena: str, almacenado: str) -> bool:
    sal_hex, _ = almacenado.split("$")
    return hash_contrasena(contrasena, bytes.fromhex(sal_hex)) == almacenado


def slug(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", texto.lower()).strip("_")


def ruta_archivo(artista: str, titulo: str) -> str:
    return f"musica/{slug(artista)}/{slug(titulo)}.mp3"


# ---------------------------------------------------------------------------
# Carga del catálogo limpio
# ---------------------------------------------------------------------------

def _entero(valor: str):
    return int(valor) if valor not in ("", None) else None


def cargar_catalogo(con: sqlite3.Connection, ruta_csv: str | Path = RUTA_CATALOGO) -> dict:
    """Llena artistas, álbumes y pistas desde catalogo_limpio.csv (idempotente)."""
    with open(ruta_csv, encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))

    cur = con.cursor()
    for fila in filas:
        cur.execute("INSERT OR IGNORE INTO artistas (nombre, genero) VALUES (?, ?)",
                    (fila["ARTISTA"], fila["GENERO"]))
        id_artista = cur.execute("SELECT id_artista FROM artistas WHERE nombre = ?",
                                 (fila["ARTISTA"],)).fetchone()[0]

        anio, mes = _entero(fila["AÑO"]), _entero(fila["MES"])
        fecha = f"{anio:04d}-{(mes or 1):02d}-01" if anio else None
        cur.execute("""INSERT OR IGNORE INTO albumes (id_artista, nombre, sello, fecha_lanzamiento)
                       VALUES (?, ?, ?, ?)""", (id_artista, fila["ALBUM"], fila["SELLO_ALBUM"], fecha))
        id_album = cur.execute("SELECT id_album FROM albumes WHERE id_artista = ? AND nombre = ?",
                               (id_artista, fila["ALBUM"])).fetchone()[0]

        cur.execute("""INSERT OR IGNORE INTO pistas
            (id_album, nombre, duracion, ruta, compositores, productor, anio, mes,
             racha_semanas, posicion_max, estado_lista)
            VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (id_album, fila["TITULO"], ruta_archivo(fila["ARTISTA"], fila["TITULO"]),
             fila["COMPOSITORES"], fila["PRODUCTOR"], anio, mes,
             _entero(fila["RACHA"]) or 0, _entero(fila["POSICIÓN"]), fila["ESTADO_LISTA"]))
    con.commit()
    return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("artistas", "albumes", "pistas")}


USUARIOS_DEMO = [
    ("Javier Alvarado", "javi@demo.mx", "Javi2026!", "1998-04-12"),
    ("Josue Andrade", "josue@demo.mx", "Josue2026!", "2001-09-30"),
    ("Hector Aguirre", "hector@demo.mx", "Hector2026!", "1995-01-05"),
]


def cargar_datos_demo(con: sqlite3.Connection) -> None:
    """Usuarios de prueba, su lista de Favoritos y algunos artistas seguidos."""
    cur = con.cursor()
    for nombre, correo, clave, nacimiento in USUARIOS_DEMO:
        cur.execute("""INSERT OR IGNORE INTO usuarios (nombre, correo, contrasena_hash, fecha_nacimiento)
                       VALUES (?, ?, ?, ?)""", (nombre, correo, hash_contrasena(clave), nacimiento))
    for (id_u,) in cur.execute("SELECT id_usuario FROM usuarios").fetchall():
        cur.execute("""INSERT OR IGNORE INTO listas_reproduccion (id_usuario, nombre, es_favoritos)
                       VALUES (?, 'Favoritos', 1)""", (id_u,))
    seguir = {"javi@demo.mx": ["The Beatles", "Nirvana", "Radiohead"],
              "josue@demo.mx": ["Dr. Dre", "The Notorious B.I.G.", "Missy Elliott"],
              "hector@demo.mx": ["Aretha Franklin", "The Beatles"]}
    for correo, artistas in seguir.items():
        for a in artistas:
            cur.execute("""INSERT OR IGNORE INTO seguidores (id_usuario, id_artista)
                           SELECT u.id_usuario, a.id_artista FROM usuarios u, artistas a
                           WHERE u.correo = ? AND a.nombre = ?""", (correo, a))
    con.commit()


def inicializar(ruta: str | Path = RUTA_BD, reiniciar: bool = False) -> sqlite3.Connection:
    """Crea (o abre) la base completa: esquema + catálogo + datos demo."""
    ruta = Path(ruta)
    if reiniciar and ruta.exists():
        ruta.unlink()
    con = conectar(ruta)
    crear_esquema(con)
    if con.execute("SELECT COUNT(*) FROM pistas").fetchone()[0] == 0:
        cargar_catalogo(con)
        cargar_datos_demo(con)
    return con


if __name__ == "__main__":
    c = inicializar(reiniciar=True)
    for t in TABLAS:
        print(f"{t:<20} {c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>4} filas")
