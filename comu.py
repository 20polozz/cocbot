# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Funcions compartides pel bot i l'ajustador."""
import ctypes
import ctypes.wintypes
import json
import os
import random
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Coordenades reals encara que Windows tingui l'escalat al 125%/150%
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import cv2
import mss
import numpy as np
import pyautogui
import pygetwindow as gw

CONGELAT = getattr(sys, "frozen", False)          # True quan s'executa com a CocBot.exe
# BASE: on es guarden les dades de l'usuari (config, analisi, plantilles). RECURSOS: fitxers del programa.
BASE = os.path.dirname(sys.executable) if CONGELAT else os.path.dirname(os.path.abspath(__file__))
RECURSOS = getattr(sys, "_MEIPASS", BASE)
DIR_PLANT = os.path.join(BASE, "plantilles")
FITXER_CONFIG = os.path.join(BASE, "config.json")


def preparar_dades():
    """Mode .exe: copia (sense sobreescriure) la configuració i les plantilles del programa a la carpeta de l'usuari."""
    if RECURSOS == BASE:
        return
    import shutil
    orig = os.path.join(RECURSOS, "plantilles")
    for arrel, _, fitxers in os.walk(orig):
        dest = os.path.join(DIR_PLANT, os.path.relpath(arrel, orig))
        os.makedirs(dest, exist_ok=True)
        for f in fitxers:
            o, d = os.path.join(arrel, f), os.path.join(dest, f)
            if f == "etiquetes.json" and os.path.exists(d):
                try:
                    with open(o, encoding="utf-8") as a, open(d, encoding="utf-8") as b:
                        tot = json.load(a)
                        tot.update(json.load(b))
                    with open(d, "w", encoding="utf-8") as b:
                        json.dump(tot, b, indent=1, ensure_ascii=False)
                except Exception:
                    pass
            elif not os.path.exists(d):
                shutil.copy2(o, d)
    cfg_o = os.path.join(RECURSOS, "config.json")
    if not os.path.exists(FITXER_CONFIG):
        shutil.copy2(cfg_o, FITXER_CONFIG)
    else:
        try:
            with open(cfg_o, encoding="utf-8") as a, open(FITXER_CONFIG, encoding="utf-8") as b:
                nou, local = json.load(a), json.load(b)

            def fusio(l, r):
                for k, v in r.items():
                    if k not in l:
                        l[k] = v
                    elif isinstance(v, dict) and isinstance(l[k], dict):
                        fusio(l[k], v)
            fusio(local, nou)
            with open(FITXER_CONFIG, "w", encoding="utf-8") as b:
                json.dump(local, b, indent=2, ensure_ascii=False)
        except Exception:
            pass


preparar_dades()
os.makedirs(DIR_PLANT, exist_ok=True)

pyautogui.FAILSAFE = True   # ratolí a la cantonada superior esquerra = aturada d'emergència
pyautogui.PAUSE = 0.01
_sct = mss.mss()
REDUCCIO = 0.5              # es compara a mitja resolució (més ràpid)


def carregar_config():
    if not os.path.exists(FITXER_CONFIG):
        return None
    with open(FITXER_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def desar_config(cfg):
    with open(FITXER_CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def titols_finestres():
    return sorted({t for t in gw.getAllTitles() if t.strip()})


class _Virtual:
    """Substitut de la finestra quan el joc és dins d'un emulador per ADB."""
    isMinimized = True          # així el botó flotant no surt (no hi ha finestra on posar-lo)
    _hWnd = None

    def __init__(self, nom):
        self.title = nom


class Finestra:
    def __init__(self, titol):
        self.titol = titol
        self.w = None
        self.adb = None             # emulador.Dispositiu quan es juga a BlueStacks/LDPlayer...
        self.fixat = False          # mentre el bot ataca no es canvia de mode
        self.actualitzar()

    @property
    def mode(self):
        return self.adb.nom if self.adb else ("Google Play Games" if self.w else None)

    def actualitzar(self):
        if self.fixat and self.adb:
            return True
        d = None
        if not self.fixat:
            try:
                import emulador
                d = emulador.trobar()
            except Exception:
                d = None
        if d is not None:
            if d is not self.adb:
                self.adb = d
            self.w = _Virtual(d.nom)
            return True
        self.adb = None
        totes = [w for w in gw.getAllWindows() if w.width > 300 and w.height > 200]
        exactes = [w for w in totes if w.title.strip() == self.titol]
        parcials = [w for w in totes if self.titol.lower() in w.title.lower()
                    and not any(n in w.title.lower() for n in ("chrome", "edge", "firefox", "opera", "bot", "cmd", "python"))]
        cands = exactes or parcials
        self.w = cands[0] if cands else None
        return self.w is not None

    @property
    def rect(self):
        """Zona interior del joc (sense barra de títol ni vores)."""
        if self.adb:
            w, h = self.adb.mida or (1920, 1080)
            return 0, 0, w, h
        try:
            hwnd = self.w._hWnd
            r = ctypes.wintypes.RECT()
            ctypes.windll.user32.GetClientRect(hwnd, ctypes.byref(r))
            p = ctypes.wintypes.POINT(0, 0)
            ctypes.windll.user32.ClientToScreen(hwnd, ctypes.byref(p))
            if r.right > 100 and r.bottom > 100:
                return p.x, p.y, r.right, r.bottom
        except Exception:
            pass
        return self.w.left, self.w.top, self.w.width, self.w.height

    def activa(self):
        if self.adb:
            return True
        try:
            act = gw.getActiveWindow()
            return act is not None and act._hWnd == self.w._hWnd
        except Exception:
            return True

    def activar(self):
        """Porta el joc al davant (amb el truc de l'Alt perquè Windows ho permeti)."""
        if self.adb or self.activa():
            return
        try:
            u = ctypes.windll.user32
            hwnd = self.w._hWnd
            if u.IsIconic(hwnd):
                u.ShowWindow(hwnd, 9)
            u.keybd_event(0x12, 0, 0, 0)
            u.SetForegroundWindow(hwnd)
            u.keybd_event(0x12, 0, 2, 0)
            u.BringWindowToTop(hwnd)
            time.sleep(0.3)
        except Exception:
            try:
                self.w.activate()
            except Exception:
                pass

    def captura(self):
        if self.adb:
            for _ in range(3):
                img = self.adb.captura()
                if img is not None:
                    return img
                time.sleep(0.5)
            raise RuntimeError("No puc fer captures de l'emulador (s'ha tancat?)")
        x, y, w, h = self.rect
        img = np.array(_sct.grab({"left": x, "top": y, "width": w, "height": h}))
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def captura_zona(self, rx1, ry1, rx2, ry2):
        if self.adb:
            img = self.captura()
            h, w = img.shape[:2]
            return img[int(ry1 * h):max(int(ry1 * h) + 1, int(ry2 * h)),
                       int(rx1 * w):max(int(rx1 * w) + 1, int(rx2 * w))].copy()
        x, y, w, h = self.rect
        zona = {"left": int(x + rx1 * w), "top": int(y + ry1 * h),
                "width": max(1, int((rx2 - rx1) * w)), "height": max(1, int((ry2 - ry1) * h))}
        return cv2.cvtColor(np.array(_sct.grab(zona)), cv2.COLOR_BGRA2BGR)

    def a_pantalla(self, rx, ry):
        x, y, w, h = self.rect
        return int(x + rx * w), int(y + ry * h)

    def a_relatiu(self, sx, sy):
        x, y, w, h = self.rect
        return (sx - x) / w, (sy - y) / h

    # ---- accions: amb emulador van per ADB (sense moure el ratolí)
    def tocar(self, sx, sy):
        if self.adb:
            self.adb.tocar(sx, sy)
        else:
            pyautogui.click(sx, sy)

    def tecla(self, nom):
        if self.adb:
            self.adb.tecla(nom)
        else:
            pyautogui.press(nom)

    def moure(self, sx, sy, duration=0.0):
        if not self.adb:
            pyautogui.moveTo(sx, sy, duration=duration)


def clicar(fin, rx, ry, jitter=0.004):
    sx, sy = fin.a_pantalla(rx + random.uniform(-jitter, jitter),
                            ry + random.uniform(-jitter, jitter))
    fin.tocar(sx, sy)


_cache = {}


def plantilla(nom, escala):
    clau = (nom, round(escala, 3))
    if clau not in _cache:
        img = cv2.imread(os.path.join(DIR_PLANT, nom + ".png"))
        if img is not None:
            f = escala * REDUCCIO
            img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        _cache[clau] = img
    return _cache[clau]


def reduir(img):
    return cv2.resize(img, None, fx=REDUCCIO, fy=REDUCCIO, interpolation=cv2.INTER_AREA)


def buscar(petita, nom, escala):
    """Busca un botó a la captura reduïda. Retorna (puntuació 0-1, rx, ry) o None."""
    t = plantilla(nom, escala)
    if t is None or t.shape[0] >= petita.shape[0] or t.shape[1] >= petita.shape[1]:
        return None
    res = cv2.matchTemplate(petita, t, cv2.TM_CCOEFF_NORMED)
    _, mx, _, loc = cv2.minMaxLoc(res)
    h, w = t.shape[:2]
    H, W = petita.shape[:2]
    return mx, (loc[0] + w / 2) / W, (loc[1] + h / 2) / H


def allunyar(fin, zoom):
    """Zoom out al màxim amb la roda del ratolí, perquè la vista sigui sempre igual."""
    if not zoom.get("activat", True):
        return
    if fin.adb:
        fin.adb.allunyar(3)
        time.sleep(0.4)
        return
    fin.activar()
    cx, cy = fin.a_pantalla(0.5, 0.45)
    pyautogui.moveTo(cx, cy)
    if zoom.get("ctrl"):
        pyautogui.keyDown("ctrl")
    try:
        for _ in range(zoom.get("passos", 12)):
            pyautogui.scroll(-500)
            time.sleep(0.05)
    finally:
        if zoom.get("ctrl"):
            pyautogui.keyUp("ctrl")
    time.sleep(0.6)


# ------------------------------------------------------------------ finestra negra (consola)
def _consola():
    try:
        return ctypes.windll.kernel32.GetConsoleWindow()
    except Exception:
        return 0


def amagar_consola():
    """Minimitza la finestra negra perquè no tapi el joc."""
    h = _consola()
    if h:
        ctypes.windll.user32.ShowWindow(h, 6)
        time.sleep(0.3)


def mostrar_consola():
    h = _consola()
    if h:
        ctypes.windll.user32.ShowWindow(h, 9)
