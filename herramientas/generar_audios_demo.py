"""
Genera pistas de audio de prueba (melodías sintetizadas, sin derechos de autor) en musica_demo/.

Solo usa la biblioteca estándar (wave, math, array). Si ffmpeg está instalado, además convierte
algunas pistas a MP3 y OGG para probar que el reproductor acepta varios formatos.

    python herramientas/generar_audios_demo.py
"""
from __future__ import annotations

import array
import math
import os
import shutil
import subprocess
import wave

FRECUENCIA = 22050                       # muestras por segundo
CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "musica_demo")

# Notas en semitonos respecto a La 440 Hz
NOTAS = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}


def frecuencia(nota: str, octava: int = 4) -> float:
    return 440.0 * 2 ** ((NOTAS[nota] + 12 * (octava - 4)) / 12)


def tono(f: float, segundos: float, volumen: float = 0.35, timbre: str = "suave") -> list[float]:
    n = int(FRECUENCIA * segundos)
    datos = []
    for i in range(n):
        t = i / FRECUENCIA
        if timbre == "suave":
            s = math.sin(2 * math.pi * f * t) + 0.3 * math.sin(4 * math.pi * f * t)
        elif timbre == "brillante":
            s = sum(math.sin(2 * math.pi * f * k * t) / k for k in range(1, 6))
        else:                                                   # "campana"
            s = math.sin(2 * math.pi * f * t) * math.exp(-3 * t) + 0.5 * math.sin(2 * math.pi * 2.76 * f * t) * math.exp(-5 * t)
        ataque, caida = min(1, i / 400), min(1, (n - i) / 800)  # envolvente para evitar clics
        datos.append(volumen * s * ataque * caida / 1.4)
    return datos


def melodia(patron: str, octava: int, pulso: float, repeticiones: int, timbre: str) -> list[float]:
    muestras: list[float] = []
    for _ in range(repeticiones):
        for simbolo in patron.split():
            nota, _, dur = simbolo.partition(":")
            dur = float(dur or 1) * pulso
            if nota == "-":
                muestras += [0.0] * int(FRECUENCIA * dur)
            else:
                oct_extra = nota.count("'")
                muestras += tono(frecuencia(nota.strip("'"), octava + oct_extra), dur, timbre=timbre)
    return muestras


def guardar_wav(ruta: str, muestras: list[float]) -> None:
    pcm = array.array("h", (int(max(-1, min(1, m)) * 32000) for m in muestras))
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FRECUENCIA)
        w.writeframes(pcm.tobytes())


PISTAS = [
    ("01 - Amanecer en Do", "C E G C' G E C:2", 4, 0.30, 6, "suave", "wav"),
    ("02 - Paseo en Sol", "G B D' G' D' B G:2 A C' E' A:2", 4, 0.25, 5, "brillante", "mp3"),
    ("03 - Lluvia de Campanas", "E' C' A F G E C:2 -", 5, 0.35, 4, "campana", "ogg"),
    ("04 - Vals de Prueba", "C:2 E G:2 E F:2 A C':2 A", 4, 0.22, 6, "suave", "wav"),
    ("05 - Escala Rapida", "C D E F G A B C' B A G F E D C:2", 4, 0.15, 6, "brillante", "mp3"),
    ("06 - Nocturno Corto", "A:2 C' E' D':2 B G:2 A:3 -", 3, 0.40, 3, "campana", "ogg"),
]


def main() -> None:
    os.makedirs(CARPETA, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    for nombre, patron, octava, pulso, rep, timbre, formato in PISTAS:
        wav = os.path.join(CARPETA, f"{nombre}.wav")
        guardar_wav(wav, melodia(patron, octava, pulso, rep, timbre))
        if formato != "wav" and ffmpeg:
            destino = os.path.join(CARPETA, f"{nombre}.{formato}")
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", wav, destino], check=True)
            os.remove(wav)
            print("✔", os.path.basename(destino))
        else:
            print("✔", os.path.basename(wav))
    print(f"\nPistas generadas en: {CARPETA}")


if __name__ == "__main__":
    main()
