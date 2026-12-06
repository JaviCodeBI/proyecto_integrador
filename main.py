"""Punto de entrada.

    python main.py            # Etapa 2: reproductor con interfaz gráfica (tkinter + pygame)
    python main.py --consola  # Etapa 1: menú de consola con los 8 casos de uso
    python main.py --demo     # Etapa 1: demostración automática de los 8 casos de uso
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

if __name__ == "__main__":
    if "--demo" in sys.argv:
        from reproductor.demo import main
    elif "--consola" in sys.argv:
        from reproductor.app import main
    else:
        from reproductor.gui import main
    main()
