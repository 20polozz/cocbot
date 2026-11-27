# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Menú d'ajustos del bot. Només cal fer-lo servir si alguna cosa no va bé."""
import os
import sys
import threading
import time

import cv2
import pyautogui
from pynput import keyboard

from comu import allunyar
from comu import DIR_PLANT, Finestra, carregar_config, desar_config, titols_finestres

_ev = threading.Event()
_ult = [None]


def _on_press(k):
    if k in (keyboard.Key.f8, keyboard.Key.f9):
        _ult[0] = k
        _ev.set()


_lis = keyboard.Listener(on_press=_on_press)
_lis.daemon = True
_lis.start()

cfg = carregar_config()
fin = None

NOMS_BOTONS = {
    "1": ("batalla", "BATALLA", "la pantalla del POBLE (botó groc de baix a l'esquerra)"),
    "2": ("buscar", "BUSCAR BATALLA", "el menú que surt en clicar Batalla"),
    "3": ("atacar", "ATACAR", "la pantalla de 'Mi ejército' (botó verd de baix a la dreta)"),
    "4": ("seguent", "SIGUIENTE", "una base enemiga, abans de llençar tropes"),
    "5": ("tornar", "VOLVER", "la pantalla final de la batalla (Victoria/Derrota)"),
}


def tecla():
    _ev.clear()
    _ev.wait()
    time.sleep(0.15)
    return _ult[0]


def punt(text):
    print(f"      {text}")
    print("      ...i prem F8")
    tecla()
    x, y = pyautogui.position()
    rx, ry = fin.a_relatiu(x, y)
    print("      Marcat!\n")
    return [round(rx, 4), round(ry, 4)]


def titol(t):
    print("\n" + "=" * 60)
    print("  " + t)
    print("=" * 60)


def preguntar(msg, defecte):
    r = input(f"  {msg} [{defecte}]: ").strip()
    return r or str(defecte)


def trobar_finestra():
    global fin
    fin = Finestra(cfg["finestra"])
    if not fin.w:
        print(f"\n  No trobo el joc ('{cfg['finestra']}'). Obre'l primer, o canvia el nom amb l'opció 6.")
        return False
    return True


# ------------------------------------------------------------------ opcions
def recapturar_boto():
    titol("TORNAR A CAPTURAR UN BOTÓ")
    print("  Fes-ho només si PROVA.bat no detecta algun botó.\n")
    for k, (_, nom, _) in NOMS_BOTONS.items():
        print(f"   {k}) {nom}")
    op = input("\n  Quin botó? (número): ").strip()
    if op not in NOMS_BOTONS or not trobar_finestra():
        return
    fitxer, nom, on = NOMS_BOTONS[op]
    print(f"\n  1. Ves al joc i posa't a {on}.")
    print(f"  2. Farem un rectangle al voltant del botó {nom}, amb 2 punts:\n")
    print("        F8 aquí -> +-----------+")
    print(f"                   |  {nom[:9]:^9} |")
    print("                   +-----------+ <- F8 aquí\n")
    print("     NO cliquis el botó, només posa-hi el ratolí a sobre i prem F8.\n")
    while True:
        a = punt("PUNT 1: ratolí a la cantonada de DALT A L'ESQUERRA del botó")
        b = punt("PUNT 2: ratolí a la cantonada de BAIX A LA DRETA del botó")
        x1, x2 = sorted([a[0], b[0]])
        y1, y2 = sorted([a[1], b[1]])
        if x2 - x1 > 0.3 or y2 - y1 > 0.3:
            print("  El rectangle és massa gran: has d'agafar NOMÉS el botó. Tornem-hi.\n")
            continue
        img = fin.captura()
        h, w = img.shape[:2]
        crop = img[int(y1 * h):int(y2 * h), int(x1 * w):int(x2 * w)]
        if crop.shape[0] < 10 or crop.shape[1] < 10:
            print("  El rectangle és massa petit. Tornem-hi.\n")
            continue
        # la nova captura passa a ser la mida de referència d'aquest botó
        crop = cv2.resize(crop, None, fx=cfg["mida_referencia"][1] / h, fy=cfg["mida_referencia"][1] / h)
        cv2.imwrite(os.path.join(DIR_PLANT, fitxer + ".png"), crop)
        print(f"  Fet! Botó {nom} desat. Comprova-ho amb PROVA.bat.")
        return


def canviar_linies():
    titol("CANVIAR ON ES LLENCEN LES TROPES")
    if not trobar_finestra():
        return
    print("  1. Ves al joc i busca una base enemiga (pantalla amb el botó SIGUIENTE).")
    print("  2. Per cada costat marcaràs 2 punts: on COMENÇA i on ACABA la línia de tropes.")
    print("     Ha de ser a l'herba de FORA de la base, lluny dels edificis.\n")
    print("              NO  /\\  NE")
    print("                 /  \\")
    print("                 \\  /")
    print("              SO  \\/  SE\n")
    input("  Quan tinguis la base enemiga a la pantalla, prem Enter aquí (faré zoom out)...")
    allunyar(fin, cfg.get("zoom", {}))
    noms = {"NE": "DALT A LA DRETA", "SE": "BAIX A LA DRETA", "SO": "BAIX A L'ESQUERRA", "NO": "DALT A L'ESQUERRA"}
    linies = {}
    for c, desc in noms.items():
        print(f"  --- Costat {c} ({desc}) ---")
        a = punt(f"Inici de la línia {c}")
        b = punt(f"Final de la línia {c}")
        linies[c] = [a, b]
    print("  --- Centre ---")
    cfg["centre"] = punt("Ratolí al MIG de la base (l'ajuntament)")
    cfg["linies"] = linies
    desar_config(cfg)
    print("  Fet! Comprova-ho amb VEURE_PUNTS.bat.")


def canviar_costat():
    titol("COSTAT PER ON ATACA")
    print("  NE = dalt a la dreta   SE = baix a la dreta")
    print("  SO = baix a l'esquerra NO = dalt a l'esquerra")
    print("  A  = aleatori (cada atac un costat diferent)\n")
    c = preguntar("Costat", "A" if cfg.get("costat_aleatori") else cfg.get("costat_atac", "SE")).upper()
    if c == "A":
        cfg["costat_aleatori"] = True
    elif c in ("NE", "SE", "SO", "NO"):
        cfg["costat_aleatori"] = False
        cfg["costat_atac"] = c
    else:
        print("  No ho entenc.")
        return
    desar_config(cfg)
    print("  Desat.")


def canviar_tropes():
    titol("QUANTITAT DE TROPES I ENCANTERIS")
    print("  Posa el número que surt a cada slot al joc (x10, x3...). Enter = no canviar.\n")
    for s in cfg["slots"]:
        if s["tipus"] in ("tropa", "encanteri"):
            s["quantitat"] = int(preguntar(f"{s['nom']} (tecla {s.get('tecla', '?').upper()})", s["quantitat"]))
    desar_config(cfg)
    print("\n  Desat. Si canvies molt l'exèrcit (altres tropes o ordre), digues-m'ho i t'ho adapto.")


def boti():
    titol("QUAN HA D'ATACAR (EXIGÈNCIA)")
    d = cfg.setdefault("decisio", {})
    print("  El bot passa a la següent base si té poc botí o si és massa forta.\n")
    d["boti_minim"] = int(preguntar("Botí mínim (or + elixir junts)", d.get("boti_minim", 600000)))
    print("\n  Amb la IA, el bot compara cada base amb les últimes que ha vist.")
    print("  Percentil 40 = només ataca bases més fàcils que el 60% de les que veu.")
    print("  Més baix = més exigent (busca més); més alt = ataca més sovint.")
    d["percentil_maxim"] = int(preguntar("Percentil màxim (10-90)", d.get("percentil_maxim", 40)))
    d["max_saltades"] = int(preguntar("Màxim de bases a saltar abans d'atacar igualment", d.get("max_saltades", 25)))
    desar_config(cfg)
    print("  Desat.")


def nom_finestra():
    titol("NOM DE LA FINESTRA DEL JOC")
    print("  Finestres obertes ara mateix:")
    for t in titols_finestres():
        print("     -", t)
    cfg["finestra"] = preguntar("\nNom de la finestra del Clash of Clans", cfg["finestra"])
    desar_config(cfg)
    print("  Desat.")


def limits():
    titol("LÍMITS")
    l = cfg["limits"]
    l["max_atacs"] = int(preguntar("Màxim d'atacs (0 = sense límit)", l["max_atacs"]))
    l["max_minuts"] = int(preguntar("Màxim de minuts funcionant (0 = sense límit)", l["max_minuts"]))
    desar_config(cfg)
    print("  Desat.")


def main():
    if not cfg:
        print("  Falta config.json a la carpeta.")
        input()
        return
    opcions = {
        "1": ("Tornar a capturar un botó (si PROVA no el detecta)", recapturar_boto),
        "2": ("Canviar on es llencen les tropes", canviar_linies),
        "3": ("Canviar el costat per on ataca", canviar_costat),
        "4": ("Canviar la quantitat de tropes/encanteris", canviar_tropes),
        "5": ("Quan ha d'atacar (botí mínim, exigència)", boti),
        "6": ("Nom de la finestra del joc", nom_finestra),
        "7": ("Límits (màxim d'atacs / minuts)", limits),
    }
    while True:
        titol("AJUSTOS DEL BOT")
        for k, (t, _) in opcions.items():
            print(f"   {k}) {t}")
        print("   0) Sortir")
        op = input("\n  Tria una opció: ").strip()
        if op == "0":
            return
        if op in opcions:
            opcions[op][1]()
            input("\n  Prem Enter per tornar al menú...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit()
