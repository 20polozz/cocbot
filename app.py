# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
"""Pas automàtic de la versió antiga (Python) al nou CocBot.exe."""
import ctypes
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)


def missatge(text, icona=0x40):
    try:
        ctypes.windll.user32.MessageBoxW(0, text, "CocBot", icona)
    except Exception:
        print(text)


try:
    import actualitzar
    actualitzar.actualitzar()
    subprocess.Popen([os.path.join(BASE, "CocBot.exe")], cwd=BASE)
except Exception as e:
    missatge("No s'ha pogut baixar el nou CocBot.exe.\n\nComprova la connexió i torna a obrir CocBot.\n"
             f"També el pots baixar de github.com/20polozz/cocbot\n\n({e})", 0x10)
