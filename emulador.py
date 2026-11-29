# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Control del Clash of Clans dins d'un emulador (BlueStacks, LDPlayer, MEmu, Nox) per ADB.

Amb ADB el bot veu la pantalla i toca dins de l'emulador directament: no mou el ratolí
ni necessita que el joc estigui al davant (pot estar en un altre escriptori o tapat).
"""
import glob
import os
import re
import shutil
import struct
import subprocess
import threading
import time

import cv2
import numpy as np

PAQUET = "com.supercell.clashofclans"
SENSE_FINESTRA = 0x08000000 if os.name == "nt" else 0
NOMS_EMULADOR = ("bluestacks", "ldplayer", "memu", "nox", "mumu")
PORTS = [5555, 5556, 5557, 5558, 5565, 5575, 5585, 5595, 5605, 5615, 5625, 7555, 62001, 62025, 21503, 16384]

_lock = threading.RLock()
_estat = {"adb": None, "adb_mirat": 0.0, "actual": None, "mirat": 0.0, "avis": 0.0}
avisos = []          # missatges per al registre (bot.log els recull)


def _avisar(text):
    if time.time() - _estat["avis"] > 120:
        _estat["avis"] = time.time()
        avisos.append(text)


# ------------------------------------------------------------------ trobar adb.exe
def _registre(clau, valor):
    try:
        import winreg
        for arrel in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(arrel, clau) as k:
                    return winreg.QueryValueEx(k, valor)[0]
            except OSError:
                pass
    except Exception:
        pass
    return None


def _candidats_adb():
    c = []
    base = os.path.dirname(os.path.abspath(__file__))
    c.append(os.path.join(base, "adb", "platform-tools", "adb.exe"))
    c.append(shutil.which("adb"))
    for clau in (r"SOFTWARE\BlueStacks_nxt", r"SOFTWARE\BlueStacks_msi5", r"SOFTWARE\BlueStacks"):
        d = _registre(clau, "InstallDir")
        if d:
            c.append(os.path.join(d, "HD-Adb.exe"))
    for clau in (r"Software\XuanZhi\LDPlayer9", r"Software\XuanZhi\LDPlayer"):
        d = _registre(clau, "InstallDir")
        if d:
            c.append(os.path.join(d, "adb.exe"))
    pfs = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")]
    for p in filter(None, pfs):
        c += [os.path.join(p, "BlueStacks_nxt", "HD-Adb.exe"), os.path.join(p, "BlueStacks_msi5", "HD-Adb.exe"),
              os.path.join(p, "BlueStacks", "HD-Adb.exe"), os.path.join(p, "Microvirt", "MEmu", "adb.exe"),
              os.path.join(p, "Nox", "bin", "nox_adb.exe"), os.path.join(p, "Netease", "MuMuPlayer-12.0", "shell", "adb.exe")]
    for u in "CDEF":
        c += glob.glob(f"{u}:\\LDPlayer\\LDPlayer*\\adb.exe")
    return [x for x in c if x and os.path.isfile(x)]


def _adb_exe():
    if _estat["adb"] and os.path.isfile(_estat["adb"]):
        return _estat["adb"]
    if time.time() - _estat["adb_mirat"] < 60:
        return None
    _estat["adb_mirat"] = time.time()
    c = _candidats_adb()
    _estat["adb"] = c[0] if c else None
    return _estat["adb"]


def _executar(args, timeout=8, binari=False):
    exe = _adb_exe()
    if not exe:
        return None
    try:
        r = subprocess.run([exe] + args, capture_output=True, timeout=timeout, creationflags=SENSE_FINESTRA)
        return r.stdout if binari else r.stdout.decode("utf-8", "replace")
    except Exception:
        return None


# ------------------------------------------------------------------ hi ha cap emulador obert?
def emulador_obert():
    try:
        import pygetwindow as gw
        return any(any(n in t.lower() for n in NOMS_EMULADOR) for t in gw.getAllTitles())
    except Exception:
        return False


def _ports_bluestacks():
    ports = []
    for f in (r"C:\ProgramData\BlueStacks_nxt\bluestacks.conf", r"C:\ProgramData\BlueStacks_msi5\bluestacks.conf"):
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                ports += [int(p) for p in re.findall(r'adb_port="(\d+)"', fh.read())]
        except OSError:
            pass
    return ports


def _dispositius():
    out = _executar(["devices"], timeout=10) or ""
    return [l.split()[0] for l in out.splitlines()[1:] if l.strip().endswith("device")]


def _te_coc(serial):
    out = _executar(["-s", serial, "shell", f"pidof {PAQUET}; dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'"],
                    timeout=8) or ""
    linies = out.strip().splitlines()
    corrent = bool(linies and linies[0].strip().split(" ")[0].isdigit())
    davant = PAQUET in out
    return corrent, davant


def trobar(forcar=False):
    """Retorna el Dispositiu on hi ha el Clash of Clans obert, o None. Resultat en memòria uns segons."""
    with _lock:
        d = _estat["actual"]
        if d is not None:
            if time.time() - _estat["mirat"] < 15 and not forcar:
                return d
            _estat["mirat"] = time.time()
            if d.serial in _dispositius() and _te_coc(d.serial)[0]:
                return d
            d.tancar()
            _estat["actual"] = None
        if not forcar and time.time() - _estat["mirat"] < 8:
            return None
        _estat["mirat"] = time.time()
        if not emulador_obert():
            return None
        if not _adb_exe():
            _avisar("He vist un emulador obert però no trobo el seu adb.exe.")
            return None
        series = _dispositius()
        if not series:
            for p in dict.fromkeys(_ports_bluestacks() + PORTS):
                _executar(["connect", f"127.0.0.1:{p}"], timeout=3)
            series = _dispositius()
        if not series:
            _avisar("Emulador obert però sense connexió ADB. Activa 'ADB' als ajustos de l'emulador "
                    "(BlueStacks: Ajustos > Avançat > Android Debug Bridge. LDPlayer: Ajustos > Altres > Depuració ADB: connexió local).")
            return None
        trobats = []
        for s in series:
            corrent, davant = _te_coc(s)
            if corrent or davant:
                trobats.append((davant, s))
        if not trobats:
            return None
        trobats.sort(reverse=True)
        try:
            _estat["actual"] = Dispositiu(trobats[0][1])
        except Exception as e:
            _avisar(f"No he pogut connectar amb l'emulador: {e}")
            return None
        return _estat["actual"]


# ------------------------------------------------------------------ el dispositiu
class Dispositiu:
    def __init__(self, serial):
        self.serial = serial
        self.nom = self._nom()
        self._shell = None
        self._lock_shell = threading.Lock()
        self.mida = None                 # (W, H) de la captura
        self.toc = None                  # info del dispositiu tàctil per sendevent
        self.mapa = None                 # transformació pantalla -> tàctil validada
        self.calibrat = False
        img = self.captura()
        if img is None:
            raise RuntimeError("no puc fer captures")
        self._llegir_tactil()

    def _nom(self):
        model = (_executar(["-s", self.serial, "shell", "getprop ro.product.model; getprop ro.product.brand"], timeout=5) or "").lower()
        exe = (_estat["adb"] or "").lower()
        if "hd-adb" in exe or "bluestacks" in model:
            return "BlueStacks"
        if "ldplayer" in exe or "ld" in model.split()[:1]:
            return "LDPlayer"
        if "memu" in exe:
            return "MEmu"
        if "nox" in exe:
            return "Nox"
        return "emulador"

    def adb(self, *args, timeout=8, binari=False):
        return _executar(["-s", self.serial] + list(args), timeout=timeout, binari=binari)

    # -------------------------------------------------------------- captura
    def captura(self):
        dades = self.adb("exec-out", "screencap", timeout=10, binari=True)
        if not dades or len(dades) < 16:
            return None
        w, h = struct.unpack("<II", dades[:8])
        mida = w * h * 4
        cap = len(dades) - mida
        if w < 100 or h < 100 or cap not in (12, 16):
            # algunes versions converteixen salts de línia: provem en PNG
            dades = self.adb("exec-out", "screencap", "-p", timeout=10, binari=True)
            if not dades:
                return None
            img = cv2.imdecode(np.frombuffer(dades, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                self.mida = (img.shape[1], img.shape[0])
            return img
        arr = np.frombuffer(dades, np.uint8, count=mida, offset=cap).reshape(h, w, 4)
        self.mida = (w, h)
        return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)

    # -------------------------------------------------------------- consola persistent (tocs ràpids)
    def _escriure(self, ordre):
        with self._lock_shell:
            for _ in range(2):
                if self._shell is None or self._shell.poll() is not None:
                    exe = _adb_exe()
                    self._shell = subprocess.Popen([exe, "-s", self.serial, "shell"], stdin=subprocess.PIPE,
                                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                                   creationflags=SENSE_FINESTRA)
                try:
                    self._shell.stdin.write((ordre + "\n").encode())
                    self._shell.stdin.flush()
                    return
                except Exception:
                    self._shell = None

    def tancar(self):
        try:
            if self._shell:
                self._shell.kill()
        except Exception:
            pass
        self._shell = None

    # -------------------------------------------------------------- pantalla tàctil (sendevent)
    def _llegir_tactil(self):
        out = self.adb("shell", "getevent -p", timeout=8) or ""
        blocs = re.split(r"add device \d+:\s*", out)[1:]
        for b in blocs:
            disp = b.split()[0]
            abs_ = {}
            part = b.split("ABS (0003):", 1)
            if len(part) < 2:
                continue
            for codi, mx in re.findall(r"([0-9a-f]{4})\s*:\s*value -?\d+, min -?\d+, max (\d+)", part[1]):
                abs_[int(codi, 16)] = int(mx)
            if 0x35 in abs_ and 0x36 in abs_:
                self.toc = {"disp": disp, "maxx": abs_[0x35], "maxy": abs_[0x36],
                            "slot": 0x2f in abs_, "id": 0x39 in abs_, "major": 0x30 in abs_,
                            "pres": 0x3a in abs_, "btn": "014a" in b.split("ABS (0003):")[0]}
                return
        self.toc = None

    def _natural(self):
        out = self.adb("shell", "wm size", timeout=5) or ""
        m = re.findall(r"(\d+)x(\d+)", out)
        return (int(m[0][0]), int(m[0][1])) if m else self.mida

    def _mapes(self):
        """Possibles transformacions de pantalla a coordenades del dispositiu tàctil."""
        mx, my = self.toc["maxx"], self.toc["maxy"]
        return {
            "rot0": lambda x, y: (x * mx, y * my),
            "rot90": lambda x, y: (mx - y * mx, x * my),
            "rot270": lambda x, y: (y * mx, my - x * my),
            "rot180": lambda x, y: (mx - x * mx, my - y * my),
        }

    def _ev(self, *ev):
        d = self.toc["disp"]
        return ";".join(f"sendevent {d} {a} {b} {c}" for a, b, c in ev)

    def _baixar(self, dits):
        """dits: llista de (slot, tx, ty). Primer contacte."""
        t = self.toc
        ev = []
        for slot, x, y in dits:
            if t["slot"]:
                ev.append((3, 0x2f, slot))
            if t["id"]:
                ev.append((3, 0x39, 100 + slot))
            if t["major"]:
                ev.append((3, 0x30, 6))
            if t["pres"]:
                ev.append((3, 0x3a, 60))
            ev += [(3, 0x35, int(x)), (3, 0x36, int(y))]
            if not t["slot"]:
                ev.append((0, 2, 0))
        if t["btn"]:
            ev.append((1, 0x14a, 1))
        ev.append((0, 0, 0))
        return self._ev(*ev)

    def _moure(self, dits):
        t = self.toc
        ev = []
        for slot, x, y in dits:
            if t["slot"]:
                ev.append((3, 0x2f, slot))
            ev += [(3, 0x35, int(x)), (3, 0x36, int(y))]
            if not t["slot"]:
                ev.append((0, 2, 0))
        ev.append((0, 0, 0))
        return self._ev(*ev)

    def _aixecar(self, slots):
        t = self.toc
        ev = []
        if t["slot"]:
            for s in slots:
                ev += [(3, 0x2f, s), (3, 0x39, -1)]
        elif t["id"]:
            ev.append((3, 0x39, -1))
        if t["btn"]:
            ev.append((1, 0x14a, 0))
        if not t["slot"]:
            ev.append((0, 2, 0))
        ev.append((0, 0, 0))
        return self._ev(*ev)

    def calibrar(self):
        """Comprova quina transformació fa que el toc caigui on toca (amb 'mostrar tocs' d'Android).
        Si cap funciona, es fa servir 'input tap' (més lent però segur)."""
        self.calibrat = True
        if not self.toc or not self.mida:
            return False
        W, H = self.mida
        rx, ry = 0.43, 0.38                       # punt asimètric al mig de l'aldea (inofensiu)
        abans = (self.adb("shell", "settings get system show_touches", timeout=5) or "0").strip()
        self.adb("shell", "settings put system show_touches 1", timeout=5)
        try:
            time.sleep(0.4)
            for nom, f in self._mapes().items():
                base = self.captura()
                x, y = f(rx, ry)
                self._escriure(self._baixar([(0, x, y)]))
                time.sleep(0.45)
                amb = self.captura()
                self._escriure(self._aixecar([0]))
                time.sleep(0.35)
                if base is None or amb is None or base.shape != amb.shape:
                    continue
                dif = cv2.absdiff(base, amb).max(axis=2)
                r = max(8, int(H * 0.025))
                cx, cy = int(rx * W), int(ry * H)
                aprop = dif[max(0, cy - r):cy + r, max(0, cx - r):cx + r]
                if aprop.size and (aprop > 40).mean() > 0.12:
                    self.mapa = f
                    return True
        finally:
            if abans != "1":
                self.adb("shell", "settings put system show_touches 0", timeout=5)
        return False

    # -------------------------------------------------------------- accions
    def tocar(self, x, y):
        """x, y en píxels de la captura."""
        W, H = self.mida or (1920, 1080)
        if self.mapa:
            tx, ty = self.mapa(x / W, y / H)
            self._escriure(self._baixar([(0, tx, ty)]) + ";sleep 0.04;" + self._aixecar([0]))
        else:
            self._escriure(f"input tap {int(x)} {int(y)}")

    def tecla(self, nom):
        codis = {"esc": 111, "escape": 111, "enter": 66, "space": 62, "back": 4}
        if nom in codis:
            c = codis[nom]
        elif len(nom) == 1 and nom.isdigit():
            c = 7 + int(nom)
        elif len(nom) == 1 and nom.isalpha():
            c = 29 + ord(nom.lower()) - ord("a")
        else:
            return
        self._escriure(f"input keyevent {c}")

    def allunyar(self, passos=3):
        """Zoom out amb dos dits que s'ajunten (pinça)."""
        if not self.mapa or not self.toc:
            return False
        f = self.mapa
        for _ in range(max(1, passos)):
            ordres = []
            for i in range(9):
                t = i / 8
                a = f(0.18 + 0.27 * t, 0.45)
                b = f(0.82 - 0.27 * t, 0.45)
                dits = [(0, *a), (1, *b)]
                ordres.append(self._baixar(dits) if i == 0 else self._moure(dits))
                ordres.append("sleep 0.02")
            ordres.append(self._aixecar([0, 1]))
            self._escriure(";".join(ordres))
            time.sleep(0.45)
        return True
