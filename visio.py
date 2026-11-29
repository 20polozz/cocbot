# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Visió: llegir el botí (OCR propi, sense Tesseract) i analitzar la base enemiga.

L'anàlisi de defenses fa servir una IA (YOLO) entrenada amb ENTRENAR_IA.bat.
Si no hi ha IA, el bot només decideix pel botí.
"""
import math
import os
from datetime import datetime

import cv2
import numpy as np

from comu import BASE, DIR_PLANT, RECURSOS

# ------------------------------------------------------------------ OCR del botí
_DIG = None
# zones dels números (relatives a una pantalla 16:9): or, elixir, fosc
ZONES_BOTI = [(0.0417, 0.1001, 0.112, 0.1353),
              (0.0417, 0.1464, 0.112, 0.1826),
              (0.0417, 0.1946, 0.112, 0.2317)]


def _digits():
    global _DIG
    if _DIG is None:
        d = np.load(os.path.join(DIR_PLANT, "digits.npz"))
        _DIG = {k: d[k] for k in d.files}
    return _DIG


def llegir_numero(img, zona, treure_ultim=False, treure_primer=False):
    h, w = img.shape[:2]
    x1, y1, x2, y2 = int(zona[0] * w), int(zona[1] * h), int(zona[2] * w), int(zona[3] * h)
    crop = img[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    m = ((hsv[:, :, 2] > 200) & (hsv[:, :, 1] < 60)).astype(np.uint8) * 255
    _, _, st, _ = cv2.connectedComponentsWithStats(m)
    ch = crop.shape[0]
    comps = sorted([s for s in st[1:] if s[3] >= 0.36 * ch and s[4] > 0.6 * ch], key=lambda s: s[0])
    if treure_ultim:
        comps = comps[:-1]          # el símbol %
    if treure_primer:
        comps = comps[1:]           # la "x" de "x10"
    if not comps:
        return None
    txt = ""
    for x, y, cw, hh, _ in comps:
        d = cv2.resize(m[y:y + hh, x:x + cw], (12, 20), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        a = d - d.mean()
        millor = max(_digits().items(),
                     key=lambda kv: (a * (kv[1] - kv[1].mean())).sum() /
                     math.sqrt((a * a).sum() * ((kv[1] - kv[1].mean()) ** 2).sum() + 1e-6))
        txt += millor[0]
    return int(txt)


def llegir_boti(img):
    """Retorna (or, elixir, fosc). Algun pot ser None si no es llegeix."""
    out = []
    for z in ZONES_BOTI:
        try:
            out.append(llegir_numero(img, z))
        except Exception:
            out.append(None)
    return tuple(out)


# ------------------------------------------------------------------ IA de defenses
def _buscar_model():
    for carpeta in (BASE, RECURSOS):
        for nom in ("model.onnx", "model.pt"):
            r = os.path.join(carpeta, "ia", nom)
            if os.path.exists(r):
                return r
    return os.path.join(RECURSOS, "ia", "model.onnx")


FITXER_MODEL = _buscar_model()
_model = None
_model_carregat = False

# Perill de cada defensa per a un atac AERI (electrodracs). 0 = no ataca l'aire.
PES_DEFAULT = {
    "AD": 3.0, "Inferno": 2.5, "Scattershot": 2.0, "AirSweeper": 1.5, "Eagle": 2.0,
    "monolith": 2.0, "Xbow": 1.2, "WizzTower": 0.8, "multi-archer-tower": 1.0,
    "hidden-tesla": 0.6, "spell-tower": 0.5, "ClanCastle": 1.2,
    # herois defensors: la Reina i el Centinela ataquen l'aire (el Rei i la Campiona no)
    "QueenPad": 1.5, "WardenPad": 0.6,
}
# Defenses on val la pena tirar congelació
CONGELABLES = ["Inferno", "Scattershot", "Eagle", "monolith", "AD"]


class _ModelONNX:
    """YOLOv8 exportat a ONNX, executat amb OpenCV (no cal torch ni ultralytics)."""

    def __init__(self, ruta):
        import json
        self.net = cv2.dnn.readNetFromONNX(ruta)
        with open(os.path.join(os.path.dirname(ruta), "noms.json"), encoding="utf-8") as f:
            self.names = {int(k): v for k, v in json.load(f).items()}

    def detectar(self, img, conf, S=960):
        h, w = img.shape[:2]
        r = min(S / w, S / h)
        nw, nh = int(round(w * r)), int(round(h * r))
        pad = np.full((S, S, 3), 114, np.uint8)
        px, py = (S - nw) // 2, (S - nh) // 2
        pad[py:py + nh, px:px + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        self.net.setInput(cv2.dnn.blobFromImage(pad, 1 / 255.0, (S, S), swapRB=True))
        out = self.net.forward()[0].T
        sc = out[:, 4:]
        cls, cf = sc.argmax(1), sc.max(1)
        k = cf >= conf
        b, cls, cf = out[k, :4], cls[k], cf[k]
        x, y = (b[:, 0] - px) / r, (b[:, 1] - py) / r
        bw, bh = b[:, 2] / r, b[:, 3] / r
        caixes = [[float(a - c / 2), float(e - d / 2), float(c), float(d)] for a, e, c, d in zip(x, y, bw, bh)]
        res = []
        for c in set(cls.tolist()):
            idx = [i for i in range(len(cls)) if cls[i] == c]
            keep = cv2.dnn.NMSBoxes([caixes[i] for i in idx], [float(cf[i]) for i in idx], conf, 0.7)
            for j in np.array(keep).flatten():
                i = idx[int(j)]
                res.append({"classe": self.names[int(c)], "conf": float(cf[i]), "x": float(x[i] / w), "y": float(y[i] / h)})
        return res


class _ModelPT:
    def __init__(self, ruta):
        from ultralytics import YOLO
        self.m = YOLO(ruta)

    def detectar(self, img, conf):
        r = self.m.predict(img, imgsz=960, conf=conf, verbose=False)[0]
        out = []
        for b in r.boxes:
            x, y, _, _ = b.xywhn[0].tolist()
            out.append({"classe": self.m.names[int(b.cls)], "conf": float(b.conf), "x": x, "y": y})
        return out


def model():
    global _model, _model_carregat
    if not _model_carregat:
        _model_carregat = True
        if os.path.exists(FITXER_MODEL):
            try:
                _model = _ModelONNX(FITXER_MODEL) if FITXER_MODEL.endswith(".onnx") else _ModelPT(FITXER_MODEL)
            except Exception as e:
                print(f"  (No he pogut carregar la IA: {e})")
    return _model


def detectar(img, conf=0.35):
    """Llista de defenses: dict(classe, conf, x, y) amb x,y relatius (0-1)."""
    m = model()
    if m is None:
        return None
    return m.detectar(img, conf)


# ------------------------------------------------------------------ geometria
ASPECTE = 16 / 9


def _d(p, q):
    return math.hypot((p[0] - q[0]) * ASPECTE, p[1] - q[1])


def dist_segment(p, a, b):
    ax, ay, bx, by, px, py = a[0] * ASPECTE, a[1], b[0] * ASPECTE, b[1], p[0] * ASPECTE, p[1]
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy or 1e-9
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def mig(linia):
    return lerp(linia[0], linia[1], 0.5)


# ------------------------------------------------------------------ anàlisi
def analitzar(img, cfg):
    """Analitza la base. Retorna un dict amb tota la informació per decidir i atacar."""
    ia = cfg.get("ia", {})
    pes = {**PES_DEFAULT, **ia.get("pesos", {})}
    sigma = ia.get("amplada_cami", 0.16)
    res = {"boti": llegir_boti(img), "defenses": None, "th": None,
           "costats": {}, "millor": None, "amenaca_total": None}

    defs = detectar(img, ia.get("confianca", 0.35))
    if defs is None:
        return res
    # Treiem coses de fora del mapa o sota la interfície
    defs = [d for d in defs if 0.03 < d["x"] < 0.97 and 0.05 < d["y"] < 0.86]
    res["defenses"] = defs
    ths = [d for d in defs if d["classe"].upper().startswith("TH")]
    if ths:
        res["th"] = max(ths, key=lambda d: d["conf"])
    nucli = (res["th"]["x"], res["th"]["y"]) if res["th"] else tuple(cfg["centre"])
    res["nucli"] = nucli
    OPOSAT = {"NE": "SO", "SO": "NE", "SE": "NO", "NO": "SE"}
    congelables = sorted((pes.get(d["classe"], 0) for d in defs if d["classe"] in CONGELABLES), reverse=True)
    n_congs = ia.get("congelacions", 5)

    res["amenaca_total"] = round(sum(pes.get(d["classe"], 0) for d in defs), 1)
    for costat, linia in cfg["linies"].items():
        # Per fer 3 estrelles els dracs han de CREUAR tota la base: entrada -> nucli -> costat oposat
        entrada = mig(linia)
        sortida = mig(cfg["linies"][OPOSAT[costat]])
        trams = [(entrada, nucli, 0.0), (nucli, sortida, 0.5)]
        s_cami = 0.0
        perill = []
        for d in defs:
            w = pes.get(d["classe"], 0)
            if w <= 0 or d["classe"] == "Eagle":    # l'Àguila arriba a tot arreu
                continue
            millor_f = 0
            for a_, b_, t0 in trams:
                dd, t = dist_segment((d["x"], d["y"]), a_, b_)
                tt = t0 + t * 0.5                     # 0 = entrada, 1 = sortida
                # al principi els dracs són tots vius i van junts: el perill pesa més
                f = math.exp(-(dd / sigma) ** 2) * (1.35 - 0.7 * tt)
                millor_f = max(millor_f, f)
            if millor_f > 0.05:
                s_cami += w * millor_f
                perill.append(d["classe"])
        # Les defenses que queden lluny del camí també les hauran d'anar a buscar per fer el 100%
        lluny = res["amenaca_total"] - s_cami
        # Les congelacions neutralitzen part del perill (les més fortes)
        alleujat = sum(congelables[:n_congs]) * 0.35
        dificultat = max(0.0, s_cami + 0.35 * max(0.0, lluny) - alleujat)
        res["costats"][costat] = {"amenaca": round(dificultat, 1), "cami": round(s_cami, 1),
                                  "perill": perill, "objectiu": sortida}
    res["millor"] = min(res["costats"], key=lambda c: res["costats"][c]["amenaca"])
    res["objectiu"] = res["costats"][res["millor"]]["objectiu"]
    return res


def objectius_congelacio(an, costat, cfg):
    """Defenses congelables a prop del camí, ordenades per quan hi arribaran els dracs."""
    if not an.get("defenses"):
        return []
    linia = cfg["linies"][costat]
    entrada = mig(linia)
    obj = an["objectiu"]
    llista = []
    for d in an["defenses"]:
        if d["classe"] not in CONGELABLES:
            continue
        dd, t = dist_segment((d["x"], d["y"]), entrada, obj)
        if dd < 0.15 or d["classe"] == "Eagle":
            prioritat = {"Inferno": 0, "Eagle": 1, "Scattershot": 2, "monolith": 3, "AD": 4}[d["classe"]]
            llista.append((t, prioritat, d))
    # primer les més perilloses; després, en l'ordre en què els dracs hi arribaran
    llista.sort(key=lambda e: (e[1], e[0]))
    return sorted([(t, d) for t, _, d in llista[:6]], key=lambda e: e[0])


# ------------------------------------------------------------------ imatge d'anàlisi
COLORS = {"AD": (0, 0, 255), "Inferno": (0, 100, 255), "Scattershot": (255, 0, 255), "Eagle": (0, 255, 255),
          "AirSweeper": (255, 255, 0), "monolith": (128, 0, 255)}


def desar_imatge(img, an, cfg, costat=None, text_extra=""):
    os.makedirs(os.path.join(BASE, "analisi"), exist_ok=True)
    out = img.copy()
    h, w = out.shape[:2]
    P = lambda p: (int(p[0] * w), int(p[1] * h))
    for c, linia in cfg["linies"].items():
        info = an["costats"].get(c, {})
        col = (0, 255, 0) if c == costat else (180, 180, 180)
        cv2.line(out, P(linia[0]), P(linia[1]), col, 4 if c == costat else 2)
        cv2.putText(out, f"{c} {info.get('amenaca', '')}", P(mig(linia)), cv2.FONT_HERSHEY_SIMPLEX, 1, col, 3)
    for d in an.get("defenses") or []:
        col = COLORS.get(d["classe"], (200, 200, 200))
        cv2.circle(out, P((d["x"], d["y"])), 18, col, 3)
        cv2.putText(out, d["classe"], (P((d["x"], d["y"]))[0] - 30, P((d["x"], d["y"]))[1] - 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
    if an.get("objectiu") and costat:
        cv2.arrowedLine(out, P(mig(cfg["linies"][costat])), P(an["objectiu"]), (0, 255, 0), 3)
    if text_extra:
        cv2.putText(out, text_extra, (20, h - 200), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 3)
    cv2.imwrite(os.path.join(BASE, "analisi", "ultima.jpg"), out, [cv2.IMWRITE_JPEG_QUALITY, 80])
    nom = os.path.join(BASE, "analisi", f"base_{datetime.now():%H%M%S}.jpg")
    cv2.imwrite(nom, out, [cv2.IMWRITE_JPEG_QUALITY, 70])
    # només guardem les 40 últimes
    fitxers = sorted(f for f in os.listdir(os.path.join(BASE, "analisi")) if f.startswith("base_"))
    for f in fitxers[:-40]:
        try:
            os.remove(os.path.join(BASE, "analisi", f))
        except OSError:
            pass


# ------------------------------------------------------------------ reconèixer l'exèrcit a la barra
DIR_SLOTS = os.path.join(DIR_PLANT, "slots")
_icones = None


def _carregar_icones():
    global _icones
    if _icones is None:
        _icones = {}
        for f in sorted(os.listdir(DIR_SLOTS)):
            if f.endswith(".png"):
                nom = f[:-4]
                _icones.setdefault(nom, []).append(cv2.imread(os.path.join(DIR_SLOTS, f)))
    return _icones


def detectar_slots(img, escala=1.0, llindar=0.75):
    """Troba cada tropa a la barra de baix. Retorna {icona: (rx, ry, puntuacio)}.
    Cada slot només es pot assignar a una tropa (la que s'hi assembla més)."""
    h, w = img.shape[:2]
    y0 = int(h * 0.83)
    barra = img[y0:, :]
    mapes = {}
    for nom, plants in _carregar_icones().items():
        millor = None
        for t in plants:
            if abs(escala - 1) > 0.01:
                t = cv2.resize(t, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
            if t.shape[0] >= barra.shape[0] or t.shape[1] >= barra.shape[1]:
                continue
            r = cv2.matchTemplate(barra, t, cv2.TM_CCOEFF_NORMED)
            millor = r if millor is None else np.maximum(millor, r)
        if millor is not None:
            mapes[nom] = (millor, t.shape)
    trobats = {}
    radi = int(50 * escala)
    while mapes:
        cand = []
        for nom, (r, _) in mapes.items():
            _, mx, _, loc = cv2.minMaxLoc(r)
            cand.append((mx, nom, loc))
        mx, nom, loc = max(cand)
        if mx < llindar:
            break
        th, tw = mapes[nom][1][:2]
        trobats[nom] = ((loc[0] + tw / 2) / w, (y0 + loc[1] + th / 2) / h, round(float(mx), 2))
        del mapes[nom]
        for r, _ in mapes.values():          # aquest slot ja està agafat
            r[:, max(0, loc[0] - radi):loc[0] + radi] = -1
    return trobats


# ------------------------------------------------------------------ seguir els electrodracs
def eixam(img, fons=None, excloure=None, prop=None):
    """Troba el grup gran de dracs (color blau elèctric). Retorna (rx, ry, mida) o None.
    'fons' és la captura d'abans de l'atac: el blau que ja hi era no compta."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, w = img.shape[:2]

    def mascara(hh):
        H, S, V = hh[:, :, 0], hh[:, :, 1], hh[:, :, 2]
        return ((H >= 85) & (H <= 105) & (S > 110) & (V > 200)).astype(np.uint8)
    m = mascara(hsv)
    if fons is not None and fons.shape == img.shape:
        mf = cv2.dilate(mascara(cv2.cvtColor(fons, cv2.COLOR_BGR2HSV)), np.ones((9, 9), np.uint8))
        m[mf > 0] = 0
    m[int(h * 0.81):, :] = 0
    m[:int(h * 0.09), :] = 0
    # zones on hem tirat congelacions: el gel és blau i es confondria amb els dracs
    for ex, ey, er in excloure or []:
        cv2.circle(m, (int(ex * w), int(ey * h)), int(er * h), 0, -1)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    if m.sum() < 60 * (w / 1920) ** 2:
        return None
    # On hi ha MÉS dracs dins d'un cercle de la mida d'una fúria (~10 caselles)?
    costat = max(3, int(h * 0.17)) | 1
    dens = cv2.boxFilter(m.astype(np.float32), -1, (costat, costat), normalize=False)
    minim = 300 * (w / 1920) ** 2
    if prop is None:
        _, mx, _, loc = cv2.minMaxLoc(dens)
        return (loc[0] / w, loc[1] / h, int(mx)) if mx >= minim else None
    # Hi pot haver altres coses blaves (la Campiona, efectes...): agafem el grup gran
    # que sigui MÉS A PROP d'on eren els dracs abans.
    petit = cv2.resize(dens, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
    pics = (petit == cv2.dilate(petit, np.ones((9, 9), np.uint8))) & (petit >= minim * 0.5)
    ys, xs = np.nonzero(pics)
    if len(xs) == 0:
        return None
    millor = None
    for x, y in zip(xs, ys):
        rx, ry = (x + 0.5) * 8 / w, (y + 0.5) * 8 / h
        d = math.hypot((rx - prop[0]) * ASPECTE, ry - prop[1])
        puntuacio = petit[y, x] * math.exp(-(d / 0.18) ** 2)
        if millor is None or puntuacio > millor[0]:
            millor = (puntuacio, rx, ry, int(petit[y, x]))
    if millor[3] < minim * 0.5 or millor[0] < minim * 0.1:      # res a prop: millor no inventar-se els dracs
        return None
    return millor[1], millor[2], millor[3]


ZONA_DANY = (0.915, 0.77, 0.99, 0.815)


def llegir_dany(img, maxim=100):
    """% de destrucció de la batalla (cantonada de baix a la dreta)."""
    try:
        n = llegir_numero(img, ZONA_DANY, treure_ultim=True)
        return n if n is not None and 0 <= n <= maxim else None
    except Exception:
        return None


ZONES_RECURSOS = {"or": (0.83, 0.027, 0.962, 0.06), "elixir": (0.83, 0.084, 0.962, 0.117)}


def llegir_recursos(img):
    """El teu or i elixir (dalt a la dreta)."""
    out = {}
    for k, z in ZONES_RECURSOS.items():
        try:
            out[k] = llegir_numero(img, z)
        except Exception:
            out[k] = None
    return out


def desar_encanteri(img, nom, dracs, desti, defs=None):
    """Imatge de cada encanteri: on creia que eren els dracs (vermell) i on l'ha tirat (groc)."""
    try:
        carpeta = os.path.join(BASE, "analisi", "encanteris")
        os.makedirs(carpeta, exist_ok=True)
        out = img.copy()
        h, w = out.shape[:2]
        for d in defs or []:
            cv2.circle(out, (int(d["x"] * w), int(d["y"] * h)), 16, (255, 255, 255), 2)
            cv2.putText(out, d["classe"], (int(d["x"] * w) - 25, int(d["y"] * h) - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
        if dracs:
            cv2.circle(out, (int(dracs[0] * w), int(dracs[1] * h)), int(h * 0.085), (0, 0, 255), 3)
            cv2.putText(out, "DRACS", (int(dracs[0] * w) - 30, int(dracs[1] * h) - int(h * 0.09)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        if desti:
            cv2.circle(out, (int(desti[0] * w), int(desti[1] * h)), 22, (0, 255, 255), 4)
        cv2.putText(out, nom, (20, h - 210), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 255, 255), 3)
        nom_f = datetime.now().strftime("%H%M%S_%f")[:9] + ".jpg"
        cv2.imwrite(os.path.join(carpeta, nom_f), cv2.resize(out, (w // 2, h // 2)), [cv2.IMWRITE_JPEG_QUALITY, 70])
        fitxers = sorted(os.listdir(carpeta))
        for f in fitxers[:-60]:
            os.remove(os.path.join(carpeta, f))
    except Exception:
        pass


def llegir_estrelles(img):
    """Estrelles aconseguides (les blanques al costat del % de destrucció)."""
    try:
        h, w = img.shape[:2]
        c = img[int(0.765 * h):int(0.825 * h), int(0.855 * w):int(0.94 * w)]
        hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
        m = ((hsv[:, :, 2] > 215) & (hsv[:, :, 1] < 50)).astype(np.uint8)
        _, _, st, _ = cv2.connectedComponentsWithStats(m)
        esc = (w / 1920) ** 2
        n = sum(1 for s in st[1:] if s[4] > 100 * esc and s[2] > 12 * w / 1920 and s[3] > 10 * h / 1080)
        return min(n, 3)
    except Exception:
        return None


def llegir_estrelles_bb(img):
    """Aldea del constructor: les estrelles són daurades (o platejades), no blanques."""
    try:
        h, w = img.shape[:2]
        c = img[int(0.765 * h):int(0.825 * h), int(0.855 * w):int(0.94 * w)]
        hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
        m = (((hsv[:, :, 0] >= 10) & (hsv[:, :, 0] <= 35) & (hsv[:, :, 1] > 120) & (hsv[:, :, 2] > 170)) |
             ((hsv[:, :, 2] > 200) & (hsv[:, :, 1] < 60))).astype(np.uint8)
        _, _, st, _ = cv2.connectedComponentsWithStats(m)
        return sum(1 for s in st[1:] if s[2] > 15 * w / 1920 and s[3] > 18 * h / 1080 and s[4] > 150 * (w / 1920) ** 2)
    except Exception:
        return None


# ------------------------------------------------------------------ dades per entrenar millor la IA
def desar_crua(img, tipus="principal", maxim=400):
    """Guarda la captura SENSE dibuixos per poder reentrenar la IA amb bases de veritat."""
    try:
        d = os.path.join(BASE, "analisi", "dades_ia", tipus)
        os.makedirs(d, exist_ok=True)
        cv2.imwrite(os.path.join(d, f"{datetime.now():%Y%m%d_%H%M%S}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        fitxers = sorted(os.listdir(d))
        for f in fitxers[:-maxim]:
            try:
                os.remove(os.path.join(d, f))
            except OSError:
                pass
    except Exception:
        pass


# ------------------------------------------------------------------ IA de l'aldea del constructor
FITXER_MODEL_BB = os.path.join(BASE, "ia", "bb", "model.onnx")
_model_bb = [None, False]


def model_bb():
    if not _model_bb[1]:
        _model_bb[1] = True
        for ruta in (FITXER_MODEL_BB, FITXER_MODEL_BB[:-5] + ".pt"):
            if os.path.exists(ruta):
                try:
                    _model_bb[0] = _ModelONNX(ruta) if ruta.endswith(".onnx") else _ModelPT(ruta)
                    break
                except Exception as e:
                    print(f"  (No he pogut carregar la IA del constructor: {e})")
    return _model_bb[0]


def detectar_bb(img, conf=0.35):
    m = model_bb()
    if m is None:
        return None
    defs = m.detectar(img, conf)
    return [d for d in defs if 0.03 < d["x"] < 0.97 and 0.04 < d["y"] < 0.86]


def _norm(nom):
    return nom.lower().replace("-", "_").replace(" ", "_")


# A qui ataca cada defensa del constructor: "terra", "aire" o "tot"; i com fa de mal
_BB_AIRE = ("air_bomb", "airbomb", "fire_cracker", "firecracker", "fire_crackers", "firecrackers", "xbow_air")
_BB_TERRA = ("cannon", "crusher", "mortar", "lava", "guard", "xbow_ground", "giant_cannon", "double_cannon", "hidden")
_BB_PES = {"mega_tesla": 3.0, "roaster": 3.0, "giant_cannon": 2.5, "crusher": 2.5, "lava": 2.0, "multi_mortar": 2.0,
           "air_bomb": 2.0, "fire_cracker": 2.0, "firecracker": 2.0, "xbow": 2.0, "archer_tower": 1.5,
           "double_cannon": 1.5, "cannon": 1.0, "guard_post": 1.2, "hidden_tesla": 1.2, "builder_hall": 1.5,
           "wall": 0.0, "o_t_t_o": 0.0}


def pes_bb(classe, aire):
    n = _norm(classe)
    if "wall" in n or "hut" in n or "storage" in n or "mine" in n or "collector" in n:
        return 0.0
    if any(k in n for k in _BB_AIRE) and not aire:
        return 0.0
    if any(k in n for k in _BB_TERRA) and aire and "tesla" not in n:
        return 0.0
    for k, v in _BB_PES.items():
        if k in n:
            return v
    return 1.0
