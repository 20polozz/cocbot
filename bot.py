# CocBot - Copyright (c) 2026 polozz. Tots els drets reservats.
# Ús personal gratuït. Prohibit vendre o redistribuir. Veure LICENSE.txt
"""Bot d'atac per a Clash of Clans (Google Play Games, PC) amb anàlisi de la base.

  python bot.py              -> ataca sol
  python bot.py --prova      -> només diu quins botons veu (no clica res)
  python bot.py --punts      -> (base enemiga a la pantalla) ensenya on llençaria les tropes
  python bot.py --analitzar  -> (base enemiga a la pantalla) analitza la base sense atacar
"""
import json
import math
import os
import random
import sys
import time
from datetime import datetime

import pyautogui
from pynput import keyboard

import coneixement
import exercit
import visio
from comu import BASE, Finestra, amagar_consola, mostrar_consola, allunyar, buscar, carregar_config, clicar, reduir, titols_finestres

cfg = carregar_config()
if not cfg:
    print("\n  ERROR: falta el fitxer config.json a la carpeta del bot.\n")
    input("  Prem Enter per tancar...")
    sys.exit()

LL = cfg.get("llindar", 0.80)
BOTONS = ["tornar", "seguent", "atacar", "buscar", "batalla"]
NOM_BOTO = {"batalla": "BATALLA (poble)", "buscar": "BUSCAR BATALLA", "atacar": "ATACAR (exèrcit)",
            "seguent": "SIGUIENTE (base enemiga)", "tornar": "VOLVER (final)"}
estat = {"pausa": False, "aturar": False}
# Estat que llegeix la interfície (app.py)
estat_ui = {"fase": "Aturat", "atacs": 0, "saltades": 0, "or": 0, "elixir": 0, "danys": [], "inici": None,
            "base": None, "exercit": [], "dany": None, "en_marxa": False}
oients_log = []                      # funcions que reben cada línia del registre
hooks = {"amagar": None, "mostrar": None}
FITXER_ATACS = os.path.join(BASE, "analisi", "atacs.json")


def fase(text):
    estat_ui["fase"] = text


def _amagar():
    if fin.adb:                      # emulador per ADB: no cal amagar res, el joc no ha d'estar al davant
        return
    (hooks["amagar"] or amagar_consola)()


def _mostrar():
    if fin.adb:
        return
    (hooks["mostrar"] or mostrar_consola)()
escala_fixada = [None]
FITXER_HISTORIAL = os.path.join(BASE, "analisi", "historial.json")


class Aturat(Exception):
    pass


class CanviAldea(Exception):
    """El joc és a l'altra aldea: cal canviar de mode."""
    pass


BOTONS_BB = ["bb_tornar", "bb_base", "bb_buscar", "bb_batalla"]


def aldea_actual():
    """'principal', 'constructor' o None segons els botons que es veuen ara."""
    r = mirar(BOTONS + BOTONS_BB)
    p = max((r[k][0] if r.get(k) else 0) for k in BOTONS)
    c = max((r[k][0] if r.get(k) else 0) for k in BOTONS_BB)
    if max(p, c) < LL or abs(p - c) < 0.08:      # cap botó clar, o dubte: no decidim
        return None
    return "principal" if p > c else "constructor"


def aldea_confirmada(vegades=3, pausa=0.5):
    """Mira la pantalla diverses vegades i només respon si totes coincideixen."""
    vist = []
    for i in range(vegades):
        a = aldea_actual()
        if a is None:
            return None
        vist.append(a)
        if i < vegades - 1:
            time.sleep(pausa)
    return vist[0] if len(set(vist)) == 1 else None


def log(msg=""):
    linia = f"  [{datetime.now():%H:%M:%S}]  {msg}" if msg else ""
    try:
        print(linia, flush=True)
    except Exception:
        pass
    try:
        os.makedirs(os.path.join(BASE, "analisi"), exist_ok=True)
        with open(os.path.join(BASE, "analisi", "registre.txt"), "a", encoding="utf-8") as f:
            f.write(linia + "\n")
    except Exception:
        pass
    for o in list(oients_log):
        try:
            o(msg)
        except Exception:
            pass


def num(n):
    return "?" if n is None else f"{n:,}".replace(",", ".")


def _on_press(k):
    if fin.adb:                      # amb emulador pots fer servir el teclat per a altres coses
        return
    if k == keyboard.Key.f10:
        estat["pausa"] = not estat["pausa"]
        log("|| PAUSA  (prem F10 per continuar)" if estat["pausa"] else ">> Continuo")
        if estat["pausa"]:
            fase("En pausa")
        if estat["pausa"]:
            _mostrar()
        else:
            _amagar()
    elif k == keyboard.Key.f12:
        estat["aturar"] = True
        log("Aturant el bot...")


def dormir(s):
    fi = time.time() + s
    while True:
        if estat["aturar"]:
            raise Aturat
        if estat["pausa"]:
            time.sleep(0.2)
            fi += 0.2
            continue
        if time.time() >= fi:
            return
        time.sleep(min(0.05, max(0, fi - time.time())))


fin = Finestra(cfg["finestra"])


# ================================================================== detecció de botons
def escala_base():
    return fin.rect[3] / cfg["mida_referencia"][1]


def mirar(noms=BOTONS):
    petita = reduir(fin.captura())
    if escala_fixada[0]:
        return {n: buscar(petita, n, escala_fixada[0]) for n in noms}
    millor = {}
    base = escala_base()
    for f in (1, 0.95, 1.05, 0.9, 1.1, 0.85, 1.15, 0.8, 1.2):
        for n in noms:
            r = buscar(petita, n, base * f)
            if r and (n not in millor or r[0] > millor[n][0]):
                millor[n] = r
                if r[0] >= 0.88:
                    escala_fixada[0] = base * f
    return millor


def veure(nom):
    r = mirar([nom])[nom]
    return r if r and r[0] >= LL else None


def esperar(nom, timeout):
    fi = time.time() + timeout
    while time.time() < fi:
        r = veure(nom)
        if r:
            return r
        dormir(0.6)
    return None


def clic(rx, ry, jitter=0.004):
    dormir(0)
    fin.activar()
    clicar(fin, rx, ry, jitter)


# ================================================================== on es poden llençar tropes
# Vora del mapa amb el zoom out màxim (punts de referència 1919x1079)
COSTATS_VORA = {"NE": ("dreta", "dalt"), "SE": ("dreta", "baix"), "SO": ("esquerra", "baix"), "NO": ("esquerra", "dalt")}
ZONES_UI = [(0.0, 0.0, 0.14, 0.25), (0.80, 0.0, 1.0, 0.20), (0.0, 0.74, 0.13, 1.0), (0.85, 0.70, 1.0, 1.0)]
dolents = set()          # punts que han donat "zona vermella" en aquesta batalla
prof_bona = {}           # per cada costat, a quina profunditat ha funcionat l'últim toc
PROFUNDITATS = (-0.03, -0.01, 0.01, 0.03, 0.05, 0.075, 0.10, 0.13, 0.16, 0.20, 0.24, 0.28)
bons = {}                # punts on ja ha funcionat un toc en aquesta batalla (per costat)


def candidats(costat):
    """Punts possibles de desplegament al llarg de la vora d'un costat: (t, endins, (x, y))."""
    vora = cfg["mapa_vora"]
    a, b = (vora[k] for k in COSTATS_VORA[costat])
    cx, cy = cfg["centre"]
    out = []
    for i in range(34):
        t = 0.03 + 0.94 * i / 33
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        dx, dy = (cx - x) * 16 / 9, cy - y
        d = math.hypot(dx, dy) or 1
        for endins in PROFUNDITATS:
            px, py = x + dx / d * endins * 9 / 16, y + dy / d * endins
            if not (0.02 < px < 0.98 and 0.10 < py < 0.83):
                continue
            if any(x1 <= px <= x2 and y1 <= py <= y2 for x1, y1, x2, y2 in ZONES_UI):
                continue
            out.append((round(t, 3), endins, (px, py)))
    return out


# ================================================================== slots
def punt_mapa(costat, t, endins):
    """Punt a la fracció t de la vora del costat, 'endins' cap al centre (mateixes unitats que candidats)."""
    vora = cfg["mapa_vora"]
    a, b = (vora[k] for k in COSTATS_VORA[costat])
    cx, cy = cfg["centre"]
    x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
    dx, dy = (cx - x) * 16 / 9, cy - y
    d = math.hypot(dx, dy) or 1
    px, py = x + dx / d * endins * 9 / 16, y + dy / d * endins
    return min(max(px, 0.02), 0.98), min(max(py, 0.10), 0.83)


def triar_slot(s):
    dormir(0)
    fin.activar()
    if cfg.get("seleccio") == "tecla" and s.get("tecla"):
        fin.tecla(s["tecla"])
    else:
        clicar(fin, *s["pos"], jitter=0.002)
    dormir(0.15)


def retall_slot(s):
    x, y = s["pos"]
    return fin.captura_zona(x - 0.02, y - 0.035, x + 0.02, y + 0.02)


def zona_numero(s):
    x, _ = s["pos"]
    return fin.captura_zona(x - 0.012, 0.853, x + 0.032, 0.888)


def slot_buit(s):
    import cv2
    return cv2.cvtColor(retall_slot(s), cv2.COLOR_BGR2HSV)[:, :, 1].mean() < 40


def ha_canviat(a, b, llindar=10):
    import cv2
    return a.shape != b.shape or cv2.absdiff(a, b).mean() > llindar


# ------------------------------------------------------------------ zona vermella (on no es pot llençar)
# Quan toques on no es pot, el joc pinta de vermell TOTA la zona prohibida durant un moment.
# La capturem i així sabem exactament on es pot llençar en aquesta base.
zona_roja = {"mask": None, "dist": None}


def _mascara_roja(abans, despres):
    import cv2
    import numpy as np
    a = cv2.resize(abans, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA).astype(np.int16)
    b = cv2.resize(despres, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA).astype(np.int16)
    d = b - a
    m = ((d[..., 2] > 22) & (d[..., 1] < 4) & (d[..., 0] < 8)).astype(np.uint8)
    h = m.shape[0]
    m[int(h * 0.84):] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    return m


def aprendre_zona_roja(abans, despres, guardar=True):
    """Si després d'un toc fallit es veu la zona vermella, la guardem per a tota la batalla."""
    import cv2
    import numpy as np
    m = _mascara_roja(abans, despres)
    frac = m.mean()
    if frac < 0.06 or frac > 0.75:            # no és la zona vermella (o és soroll)
        return False
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    zona_roja["mask"] = m
    zona_roja["dist"] = cv2.distanceTransform((1 - m).astype(np.uint8), cv2.DIST_L2, 3) / m.shape[0]
    if guardar:
        try:
            d = os.path.join(BASE, "analisi", "zona_roja")
            os.makedirs(d, exist_ok=True)
            vis = despres.copy()
            gran = cv2.resize(m, (vis.shape[1], vis.shape[0]), interpolation=cv2.INTER_NEAREST)
            vis[gran > 0] = (vis[gran > 0] * 0.5 + np.array([0, 0, 255]) * 0.5).astype(np.uint8)
            cv2.imwrite(os.path.join(d, f"{datetime.now():%H%M%S}.jpg"), cv2.resize(vis, None, fx=0.5, fy=0.5))
            for f in sorted(os.listdir(d))[:-20]:
                os.remove(os.path.join(d, f))
        except Exception:
            pass
    return True


def _info_zona(p):
    """(és vermell?, distància a la zona vermella en fracció de l'alçada) d'un punt relatiu."""
    m, dist = zona_roja["mask"], zona_roja["dist"]
    if m is None:
        return False, None
    h, w = m.shape
    x, y = min(w - 1, max(0, int(p[0] * w))), min(h - 1, max(0, int(p[1] * h)))
    return bool(m[y, x]), float(dist[y, x])


def sondejar_zona_roja(s):
    """Amb una tropa seleccionada, toca l'ajuntament (segur que és prohibit) per veure tota la zona vermella."""
    try:
        an_nucli = estat_atac.get("nucli") or tuple(cfg["centre"])
        triar_slot(s)
        ref = fin.captura()
        n0 = zona_numero(s)
        clic(*an_nucli, jitter=0.0)
        time.sleep(0.12)
        despres = fin.captura()
        if ha_canviat(zona_numero(s), n0):
            log("   (el centre era lliure: hi ha caigut una tropa)")
            return False
        ok = aprendre_zona_roja(ref, despres)
        log("   Zona vermella detectada: llenço just fora" if ok else "   (no he vist la zona vermella; provo punt per punt)")
        return ok
    except Exception as e:
        log(f"   (zona vermella: {e})")
        return False


estat_atac = {}


def ordenar(cands, costat, tg):
    pref = prof_bona.get(costat, 0.02)
    if zona_roja["mask"] is not None:
        info = {c[2]: _info_zona(c[2]) for c in cands}
        fora = [c for c in cands if not info[c[2]][0]]
        if fora:
            # just fora de la zona vermella (ni a dins ni massa lluny, que potser ja és fora del mapa)
            return sorted(fora, key=lambda c: abs(c[0] - tg) * 1.0 + abs(info[c[2]][1] - 0.025) * 12)
    return sorted(cands, key=lambda c: abs(c[0] - tg) * 1.0 + abs(c[1] - pref) * 1.5)


def llencar_tropes(s, costat, n, t0, t1):
    """Llença n tropes repartides entre t0 i t1. Comprova cada toc: si el número no baixa,
    aquell punt és zona vermella i prova el següent més a prop."""
    triar_slot(s)
    cands = candidats(costat)
    base = zona_numero(s)
    ref = fin.captura() if zona_roja["mask"] is None else None
    posades = 0
    for i in range(max(1, n)):
        tg = t0 + (t1 - t0) * (i + 0.5) / max(1, n)
        intents = 0
        for c in ordenar(cands, costat, tg):
            clau = (costat, c[0], c[1])
            if clau in dolents:
                continue
            intents += 1
            if intents > 12:
                break
            if intents % 6 == 0 and veure("tornar"):
                return posades
            clic(*c[2], jitter=0.002)
            dormir(0.15)
            ara = zona_numero(s)
            if ha_canviat(ara, base):
                base = ara
                posades += 1
                prof_bona[costat] = c[1]
                bons.setdefault(costat, []).append(c)
                break
            dolents.add(clau)
            if ref is not None and zona_roja["mask"] is None:
                if aprendre_zona_roja(ref, fin.captura()):
                    log("   Zona vermella detectada: llenço just fora")
                    break                       # tornem a ordenar els punts amb la zona coneguda
            if slot_buit(s):
                return posades
        if slot_buit(s):
            break
    # si encara en queden (en tenia més de les que deia el config), les posem als punts bons
    valids = [c for c in ordenar(cands, costat, (t0 + t1) / 2) if (costat, c[0], c[1]) not in dolents][:16]
    k = 0
    while valids and not slot_buit(s) and k < 30:
        if k % 6 == 5 and veure("tornar"):          # la batalla s'ha acabat: prou clics
            break
        clic(*valids[k % len(valids)][2], jitter=0.004)
        dormir(0.08)
        k += 1
    return posades


def llencar_un(s, costat, t, rapid=False):
    """Herois i màquina de setge: prova a prop de t; si no pot, la resta del costat;
    i si tampoc, els costats del costat."""
    triar_slot(s)
    dormir(0.1)
    abans = retall_slot(s)
    veins = {"NE": ["SE", "NO"], "SE": ["NE", "SO"], "SO": ["SE", "NO"], "NO": ["NE", "SO"]}
    plans = [(costat, t, 10)] if rapid else [(costat, t, 12), (costat, 0.5, 24)] + [(v, 0.5, 14) for v in veins[costat]]
    for intent, (c_costat, c_t, maxim) in enumerate(plans):
        if _provar_un(s, abans, c_costat, c_t, maxim):
            if intent >= 2:
                log(f"   {s['nom']}: la cantonada era zona vermella, l'he posat pel costat {c_costat}")
            return True
    if not rapid:
        log(f"   {s['nom']}: no l'he pogut llençar (tot és zona vermella?)")
    return False


def barra_vida(s):
    """Quan una màquina de setge o un heroi és al camp, surt una barra de vida verda sobre el slot."""
    import cv2
    x, y = s["pos"]
    c = fin.captura_zona(x - 0.018, 0.825, x + 0.018, 0.855)
    hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
    verd = (hsv[:, :, 0] >= 35) & (hsv[:, :, 0] <= 85) & (hsv[:, :, 1] > 110) & (hsv[:, :, 2] > 140)
    return verd.mean() > 0.1


def llencar_setge(s, costat, t):
    """Com una tropa més: UN clic al slot i tocar el mapa.
    Està llençada quan la carta es torna grisa o li surt la seva barra de vida verda.
    Mai tornem a tocar el slot un cop llençada (activaria la seva habilitat i explotaria)."""
    if slot_buit(s):
        log(f"   {s['nom']}: la carta és grisa abans de llençar-la (no hi és?)")
        return False
    vida_abans = barra_vida(s)          # si ja hi ha verd (barra d'una carta del costat) no ens hi fiem
    ref = [None]                        # com es veu la carta just després de seleccionar-la

    def llencada():
        if slot_buit(s) or (barra_vida(s) and not vida_abans):
            return True
        # en llençar-la la carta deixa d'estar aixecada i canvia (barra de vida, retrat...)
        return ref[0] is not None and ha_canviat(retall_slot(s), ref[0], 14)

    # primer els punts on ja ha caigut algun drac (segur que són vàlids), després la resta
    previs = sorted(bons.get(costat, []), key=lambda c: abs(c[0] - t))
    cands = previs[:8] + [c for c in ordenar(candidats(costat), costat, t)
                          if (costat, c[0], c[1]) not in dolents and c not in previs][:24]
    t0 = time.time()
    for i, c in enumerate(cands):
        if i % 6 == 0:                      # (re)seleccionar només si encara no és al camp
            if i and llencada():
                break
            fin.activar()
            clicar(fin, *s["pos"], jitter=0.002)
            dormir(0.4)
            ref[0] = retall_slot(s)
        clic(*c[2])
        dormir(0.5)
        if llencada():
            break
    if llencada():
        log(f"   {s['nom']} llençada ({time.time() - t0:.1f} s)")
        return True
    log(f"   {s['nom']}: no l'he pogut llençar")
    return False


def _provar_un(s, abans, costat, t, maxim):
    provats = 0
    for c in ordenar(candidats(costat), costat, t):
        clau = (costat, c[0], c[1])
        if clau in dolents:
            continue
        provats += 1
        if provats > maxim:
            break
        clic(*c[2])
        dormir(0.25)
        if ha_canviat(retall_slot(s), abans, 18) or barra_vida(s):
            prof_bona[costat] = c[1]
            return True
        dolents.add(clau)
    return False


usos_encanteri = {}


def maxim_usos(s):
    """Quants encanteris d'aquesta carta portes (segons la pantalla de l'exèrcit), o None si no ho sé."""
    cid = (s.get("icona") or s.get("id") or "").replace("_cc", "")
    if not cid:
        return None
    n = sum(c.get("quantitat") or 0 for c in (estat_ui.get("exercit_pantalla") or [])
            if c.get("id") == cid and c.get("categoria") in ("encanteri", "castell"))
    return n or None


def tirar_encanteri(s, punt, motiu=""):
    usos_encanteri[id(s)] = usos_encanteri.get(id(s), 0) + 1
    triar_slot(s)
    clic(min(max(punt[0], 0.03), 0.97), min(max(punt[1], 0.1), 0.82), jitter=0.003)
    log(f"   {s['nom']} {motiu}")


# ================================================================== pla d'atac
def slots_per_rol(rol):
    return [s for s in cfg["slots"] if s.get("rol") == rol and not s.get("absent")]


# ------------------------------------------------------------------ reconeixement genèric de l'exèrcit
# A Google Play Games cada carta té una tecla: tropes 1-9, màquina de setge Z/X, herois Q W E R T,
# encanteris A S D F G H. Prement cada tecla la carta es "aixeca": així trobem on és cada carta
# sigui quin sigui l'exèrcit, i per la tecla en sabem la categoria.
TECLES = [("1", "tropa"), ("2", "tropa"), ("3", "tropa"), ("4", "tropa"), ("5", "tropa"), ("6", "tropa"),
          ("7", "tropa"), ("8", "tropa"), ("9", "tropa"), ("z", "setge"), ("x", "setge"),
          ("q", "heroi"), ("w", "heroi"), ("e", "heroi"), ("r", "heroi"), ("t", "heroi"),
          ("a", "encanteri"), ("s", "encanteri"), ("d", "encanteri"), ("f", "encanteri"),
          ("g", "encanteri"), ("h", "encanteri")]
# Rol de les cartes que reconeixem per la icona
ROL_ICONA = {"electrodrac": ("drac", "Electrodracs", "tropa"), "globus_esquelet": ("globus", "Globus esquelet", "tropa"),
             "barbar": ("neteja", "Bàrbars", "tropa"), "dirigible": ("setge", "Màquina de setge", "heroi"),
             "dirigible_buit": ("setge", "Màquina de setge", "heroi"), "rei": ("embut", "Rei bàrbar", "heroi"),
             "campiona": ("embut", "Campiona reial", "heroi"), "centinela": ("centinela", "Gran Centinela", "heroi"),
             "duc_drac": ("heroi_aire", "Duc drac", "heroi"), "furia": ("furia", "Fúria", "encanteri"),
             "congelacio": ("congelacio", "Congelació", "encanteri"),
             "congelacio_cc": ("congelacio_cc", "Congelació (castell)", "encanteri")}
HABILITAT = {"embut": 7, "heroi_aire": 10, "centinela": 14, "heroi": 10}
exercit_cache = {"firma": None, "slots": None}


def _barra(img):
    h = img.shape[0]
    return img[int(h * 0.835):, :]


def _regions_canviades(a, b):
    import cv2
    import numpy as np
    d = cv2.absdiff(a, b).mean(axis=2).mean(axis=0)
    on = d > 9
    runs, st = [], None
    for x, o in enumerate(on):
        if o and st is None:
            st = x
        if (not o or x == len(on) - 1) and st is not None:
            if x - st >= 0.025 * len(on):
                runs.append((st, x))
            st = None
    return runs


def _firma(img):
    import cv2
    return cv2.resize(_barra(img), (96, 12), interpolation=cv2.INTER_AREA).astype("int16")


def descobrir_cartes():
    """Prem cada tecla i mira quina carta s'aixeca. Retorna [(tecla, categoria, x0, x1)] en relatiu."""
    fin.activar()
    dormir(0.2)
    ant = _barra(fin.captura())
    W = ant.shape[1]
    cartes, pendent = {}, None
    actual = None
    for tecla, cat in TECLES:
        fin.tecla(tecla)
        time.sleep(0.28)
        ara = _barra(fin.captura())
        regs = _regions_canviades(ant, ara)
        ant = ara
        if not regs:
            if actual is None and pendent is None:
                pendent = (tecla, cat)          # potser ja estava seleccionada d'entrada
            continue
        nova = max(regs, key=lambda r: r[0])     # les cartes van en el mateix ordre que les tecles
        if len(regs) >= 2 and pendent and min(regs, key=lambda r: r[0]) != nova:
            vella = min(regs, key=lambda r: r[0])
            cartes[pendent[0]] = (pendent[1], vella)
            pendent = None
        if actual is not None and abs(nova[0] - actual[0]) < 0.02 * W and len(regs) == 1:
            continue                              # només s'ha desseleccionat l'anterior
        cartes[tecla] = (cat, nova)
        actual = nova
    out = []
    for tecla, (cat, (x0, x1)) in cartes.items():
        out.append((tecla, cat, x0 / W, x1 / W))
    out.sort(key=lambda c: c[2])
    # eliminar solapaments (ens quedem el primer)
    net = []
    for c in out:
        if not net or c[2] > net[-1][3] - 0.01:
            net.append(c)
    return net


def descobrir_cartes_imatge(img):
    """Troba les cartes de la barra pels espais foscos entre elles (sense clicar ni prémer res).
    Tipus: les primeres N són tropes i després la màquina de setge (segons la pantalla 'Mi ejército');
    les que no tenen comptador 'xN' a dalt són herois; la resta, encanteris."""
    import cv2
    h, w = img.shape[:2]
    band = img[int(h * 0.861):int(h * 0.981)]
    v = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)[:, :, 2]
    gap = (v < 75).mean(axis=0) > 0.88
    runs, st = [], None
    for x, o in enumerate(~gap):
        if o and st is None:
            st = x
        if (not o or x == len(gap) - 1) and st is not None:
            if 0.049 * w <= x - st <= 0.071 * w:
                runs.append((st, x))
            st = None
    ex = estat_ui.get("exercit_pantalla") or []
    n_t = len([c for c in ex if c["categoria"] == "tropa"])
    n_s = 1 if any(c["categoria"] == "setge" or (c["categoria"] == "castell" and c.get("tipus") == "setge") for c in ex) else 0
    n_h = len([c for c in ex if c["categoria"] == "heroi"])
    out = []
    vist_heroi = False
    for i, (a, b) in enumerate(runs):
        top = cv2.cvtColor(img[int(h * 0.859):int(h * 0.891), a + int((b - a) * 0.45):b - 4], cv2.COLOR_BGR2HSV)
        te_comptador = ((top[:, :, 2] > 215) & (top[:, :, 1] < 45)).mean() > 0.06
        if ex and i < n_t:
            cat = "tropa"
        elif ex and i < n_t + n_s:
            cat = "setge"
        elif ex and n_h and i < n_t + n_s + n_h:
            cat = "heroi"                      # sabem quants herois portes (pantalla "Mi ejército")
            vist_heroi = True
        elif ex and n_h:
            cat = "encanteri"
        elif not te_comptador and (not vist_heroi or out[-1][1] == "heroi"):
            cat = "heroi"
            vist_heroi = True
        elif not ex and not vist_heroi:
            cat = "tropa"
        else:
            cat = "encanteri"
        out.append((f"c{i + 1}", cat, a / w, b / w))
    return out


def descobrir_cartes_clic():
    """Com descobrir_cartes però CLICANT (Google Play Games no sempre accepta tecles simulades).
    Clica al llarg de la barra; la carta clicada s'aixeca i així en sabem els límits."""
    fin.activar()
    dormir(0.2)
    ant = _barra(fin.captura())
    W = ant.shape[1]
    regions = []
    x = 0.13
    while x < 0.87:
        if any(r[0] - 0.005 * W <= x * W <= r[1] + 0.005 * W for r in regions):
            x += 0.02
            continue
        clicar(fin, x, 0.915, jitter=0)
        time.sleep(0.3)
        ara = _barra(fin.captura())
        regs = _regions_canviades(ant, ara)
        ant = ara
        dins = [r for r in regs if r[0] - 4 <= x * W <= r[1] + 4]
        if dins:
            regions.append(dins[0])
            x = dins[0][1] / W + 0.01
        else:
            x += 0.03
    regions.sort()
    # categories: per l'exèrcit llegit a la pantalla "Mi ejército" (mateix ordre que la barra)
    ex = estat_ui.get("exercit_pantalla") or []
    n_t = len([c for c in ex if c["categoria"] == "tropa"])
    n_s = 1 if any(c["categoria"] == "setge" or (c["categoria"] == "castell" and c.get("tipus") == "setge") for c in ex) else 0
    n_e = len([c for c in ex if c["categoria"] == "encanteri" or (c["categoria"] == "castell" and c.get("tipus") == "encanteri")])
    n_h = max(0, len(regions) - n_t - n_s - n_e)          # els herois són els del mig
    ordre = ["tropa"] * n_t + ["setge"] * n_s + ["heroi"] * n_h + ["encanteri"] * n_e
    out = []
    for i, (x0, x1) in enumerate(regions):
        cat = ordre[i] if i < len(ordre) else "encanteri"
        out.append((f"c{i + 1}", cat, x0 / W, x1 / W))
    return out


def _identificar(img, x0, x1):
    """Compara la carta amb les icones conegudes."""
    import cv2
    h, w = img.shape[:2]
    carta = img[int(h * 0.855):int(h * 0.985), max(0, int(x0 * w) - 4):min(w, int(x1 * w) + 4)]
    millor = (0, None)
    for nom, plants in visio._carregar_icones().items():
        for t in plants:
            esc = escala_base()
            if abs(esc - 1) > 0.01:
                t = cv2.resize(t, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)
            if t.shape[0] > carta.shape[0] or t.shape[1] > carta.shape[1]:
                continue
            v = cv2.minMaxLoc(cv2.matchTemplate(carta, t, cv2.TM_CCOEFF_NORMED))[1]
            if v > millor[0]:
                millor = (v, nom)
    return millor[1] if millor[0] >= 0.72 else None, carta


def llegir_exercit(r_atacar):
    """A la pantalla 'Mi ejército': mira quines tropes, herois i encanteris portes."""
    try:
        img = fin.captura()
        esc = escala_fixada[0] or escala_base()
        cartes = exercit.llegir(img, (r_atacar[1], r_atacar[2]), esc)
    except Exception as e:
        log(f"   (no he pogut llegir l'exèrcit: {e})")
        return
    if not cartes:
        return
    estat_ui["exercit_pantalla"] = cartes
    noms = [f"{c['nom']}" + (f" x{c['quantitat']}" if c.get("quantitat") and c["categoria"] != "heroi" else "")
            for c in cartes if c.get("id")]
    desconegudes = [c for c in cartes if not c.get("id")]
    log(f"   El teu exèrcit: {', '.join(noms) if noms else '(cap carta reconeguda)'}")
    if desconegudes:
        log(f"   Hi ha {len(desconegudes)} cartes que no conec: digues-me què són a CocBot → Exèrcit (només cal un cop).")
    firma = tuple(sorted((c["categoria"], c.get("id") or c["fitxer"]) for c in cartes))
    if firma != exercit_cache.get("firma_pantalla"):
        exercit_cache.update(firma_pantalla=firma, slots=None, firma=None)   # exèrcit nou: tornar a mirar la barra


def reconeixer_exercit(img):
    """Descobreix les cartes de la barra (amb les tecles) i les identifica amb l'exèrcit llegit abans."""
    import cv2
    firma = _firma(img)
    if exercit_cache["slots"] is not None and exercit_cache["firma"] is not None and \
            abs(firma - exercit_cache["firma"]).mean() < 12:
        slots = exercit_cache["slots"]
    else:
        log("   Mirant on és cada carta a la barra...")
        cartes = descobrir_cartes_imatge(img)
        if len(cartes) < 3:
            cartes = descobrir_cartes_clic()
        h, w = img.shape[:2]
        amb_crop = [(t, c, x0, x1, img[int(h * 0.855):int(h * 0.985), int(x0 * w):int(x1 * w)]) for t, c, x0, x1 in cartes]
        ids = exercit.assignar_barra(amb_crop, estat_ui.get("exercit_pantalla") or [])
        slots = []
        carpeta = os.path.join(BASE, "analisi", "exercit")
        os.makedirs(carpeta, exist_ok=True)
        n_tropes = 0
        for (tecla, cat, x0, x1, crop), cid in zip(amb_crop, ids):
            if cid is None:                                 # sense pantalla d'exèrcit: provem amb les icones antigues
                icona, _ = _identificar(img, x0, x1)
                cid = {"dirigible": "dirigible_batalla", "dirigible_buit": "dirigible_batalla"}.get(icona, icona)
                if cid not in coneixement.CARTES:
                    cid = None
            try:
                cv2.imwrite(os.path.join(carpeta, f"{tecla}.png"), crop)
            except Exception:
                pass
            rol = coneixement.rol(cid, cat, primera_tropa=(n_tropes == 0))
            if cat == "tropa" and cid and coneixement.info(cid)[2].get("rol") == "drac" and n_tropes > 0:
                rol = "drac"
            if cat == "tropa":
                n_tropes += 1
            nom = coneixement.nom(cid) if cid else {"tropa": "Tropa", "setge": "Màquina de setge",
                                                    "heroi": "Heroi", "encanteri": "Encanteri"}[cat] + f" ({tecla.upper()})"
            tipus = {"tropa": "tropa", "setge": "heroi", "heroi": "heroi", "encanteri": "encanteri"}[cat]
            slot = {"nom": nom, "id": cid, "rol": rol, "tipus": tipus, "tecla": tecla, "icona": None,
                    "pos": [round((x0 + x1) / 2, 4), 0.915],
                    "img": f"/analisi/exercit/{tecla}.png?t={int(time.time())}",
                    "quantitat": 10 if rol == "drac" else 5}
            if rol in coneixement.HABILITAT:
                slot["habilitat"] = coneixement.HABILITAT[rol]
            slots.append(slot)
        if not slots:
            log("   No he pogut descobrir les cartes de la barra: faig servir les icones conegudes.")
            slots = _slots_per_icones(img)
        exercit_cache.update(firma=firma, slots=slots)
    cfg["slots"] = slots
    for s_ in slots:
        s_["absent"] = False
    estat_ui["exercit"] = [{"nom": s_["nom"], "icona": s_.get("icona"), "img": s_.get("img"), "rol": s_["rol"]} for s_ in slots]
    log("   Barra: " + ", ".join(f"{s_['nom']} [{s_['tecla'].upper()}→{s_['rol']}]" for s_ in slots))


def _slots_per_icones(img):
    trobats = visio.detectar_slots(img, escala_base())
    slots = []
    for icona, (x, y, _) in sorted(trobats.items(), key=lambda kv: kv[1][0]):
        if icona not in ROL_ICONA:
            continue
        rol, nom, tipus = ROL_ICONA[icona]
        s_ = {"nom": nom, "rol": rol, "tipus": tipus, "icona": icona, "tecla": "?", "pos": [round(x, 4), round(y, 4)],
              "img": f"/slots/{icona}.png", "quantitat": 10 if rol == "drac" else 5}
        if rol in HABILITAT:
            s_["habilitat"] = HABILITAT[rol]
        slots.append(s_)
    return slots


OPOSAT = {"NE": "SO", "SO": "NE", "SE": "NO", "NO": "SE"}


# ------------------------------------------------------------------ pla d'atac segons la base
ultim_costat = [None]


def _vora(costat):
    vora = cfg["mapa_vora"]
    return tuple(vora[k] for k in COSTATS_VORA[costat])


def _cantonada_comuna(c1, c2):
    """t (0 o 1) de la cantonada que comparteixen dos costats veïns, per a cada costat."""
    comuna = set(COSTATS_VORA[c1]) & set(COSTATS_VORA[c2])
    if not comuna:
        return None
    k = comuna.pop()
    return COSTATS_VORA[c1].index(k) * 1.0, COSTATS_VORA[c2].index(k) * 1.0


def _amenaces_costat(an, costat):
    """Perill aeri a la meitat 'esquerra' (t<0.5) i 'dreta' del costat, i al nucli."""
    pes = {**visio.PES_DEFAULT, **cfg.get("ia", {}).get("pesos", {})}
    a, b = _vora(costat)
    nucli = an.get("nucli") or tuple(cfg["centre"])
    esq = dre = nuc = total = 0.0
    for d in an.get("defenses") or []:
        w = pes.get(d["classe"], 0)
        if w <= 0:
            continue
        total += w
        dd, t = visio.dist_segment((d["x"], d["y"]), a, b)
        f = math.exp(-(dd / 0.33) ** 2)
        if t < 0.5:
            esq += w * f
        else:
            dre += w * f
        if visio._d((d["x"], d["y"]), nucli) < 0.22:
            nuc += w
    return esq, dre, nuc, total


def _t_objectiu(an, costat, classes):
    """On (t del costat) queden els edificis que volem (logros) o la defensa aèria més propera a l'entrada."""
    a, b = _vora(costat)
    defs = [d for d in an.get("defenses") or [] if d["classe"] in classes]
    if not defs:
        return None
    millor = min(defs, key=lambda d: visio.dist_segment((d["x"], d["y"]), a, b)[0])
    return visio.dist_segment((millor["x"], millor["y"]), a, b)[1]


def _historial_plans():
    """Atacs guardats que tenen pla i resultat."""
    try:
        with open(FITXER_ATACS, encoding="utf-8") as f:
            tots = json.load(f)
    except Exception:
        return []
    return [a for a in tots if a.get("pla") and a.get("dany") is not None]


def puntuacio_plans(noms):
    """Com de bé ha anat cada pla, descomptant la dificultat de la base.
    Retorna {nom: (valor, vegades)}. El valor inclou un plus per als plans poc provats (per explorar)."""
    h = _historial_plans()[-300:]
    if len(h) < 4:
        return {}
    # dany esperat segons la dificultat (regressió lineal simple dany ~ perill)
    xs = [a.get("amenaca") for a in h if a.get("amenaca") is not None]
    if len(xs) >= 6:
        ys = [a["dany"] for a in h if a.get("amenaca") is not None]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        vx = sum((x - mx) ** 2 for x in xs) or 1e-9
        pend = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx
        esperat = lambda a: my + pend * ((a.get("amenaca") if a.get("amenaca") is not None else mx) - mx)
    else:
        mitja = sum(a["dany"] for a in h) / len(h)
        esperat = lambda a: mitja
    n_total = len(h)
    res = {}
    for nom in noms:
        dels = [a for a in h if a["pla"] == nom]
        if not dels:
            res[nom] = (99.0, 0)                       # mai provat: cal provar-lo
            continue
        resid = sum(a["dany"] - esperat(a) + (8 if a.get("estrelles") == 3 else 0) for a in dels) / len(dels)
        res[nom] = (resid + 12 * math.sqrt(math.log(n_total + 1) / len(dels)), len(dels))
    return res


def triar_pla(an, costat):
    """Decideix com repartir l'atac segons on són les defenses d'aquesta base."""
    pla = {"nom": "escampat", "text": "dracs escampats per tot el costat",
           "dracs": [(costat, 0.1, 0.9, 1.0)], "embut": (costat, 0.1, 0.9), "centre": (costat, 0.5),
           "entrada": visio.mig(cfg["linies"][costat])}
    if not an.get("defenses"):
        return pla
    esq, dre, nuc, total = _amenaces_costat(an, costat)
    costats = an.get("costats") or {}
    am = {c: v["amenaca"] for c, v in costats.items()}
    veins = {"NE": ["SE", "NO"], "SE": ["NE", "SO"], "SO": ["SE", "NO"], "NO": ["NE", "SO"]}
    opcions = []
    # 1) Pinça: el costat veí és gairebé igual de feble -> mig exèrcit per cada costat, junts a la cantonada
    v = min(veins[costat], key=lambda c: am.get(c, 1e9))
    if am and am.get(v, 1e9) <= am[costat] * 1.10 + 0.5:
        tc = _cantonada_comuna(costat, v)
        if tc:
            ta, tb = tc
            ra = (0.45, 0.95) if ta == 1 else (0.05, 0.55)
            rb = (0.45, 0.95) if tb == 1 else (0.05, 0.55)
            corner = visio.lerp(*_vora(costat), ta)
            opcions.append({"nom": "pinça", "text": f"dos fronts: {costat} i {v}, tancant per la cantonada",
                            "dracs": [(costat, *ra, 0.5), (v, *rb, 0.5)],
                            "embut": (costat, ra[0], ra[1]), "centre": (costat, (ra[0] + ra[1]) / 2),
                            "entrada": corner, "pes": 2})
    # 2) Una meitat del costat és molt més perillosa -> entrem per la meitat feble
    if max(esq, dre) > 1.6 * min(esq, dre) + 1.0:
        r = (0.05, 0.6) if esq < dre else (0.4, 0.95)
        opcions.append({"nom": "meitat feble", "text": f"concentrat a la meitat {'esquerra' if esq < dre else 'dreta'} del costat (l'altra és més perillosa)",
                        "dracs": [(costat, *r, 1.0)], "embut": (costat, r[0], r[1]),
                        "centre": (costat, (r[0] + r[1]) / 2),
                        "entrada": visio.lerp(*_vora(costat), (r[0] + r[1]) / 2), "pes": 3})
    # 3) Les defenses fortes són al mig -> dracs junts cap al nucli
    if total and nuc / total > 0.45:
        opcions.append({"nom": "nucli", "text": "dracs junts cap al nucli (allà hi ha les defenses fortes)",
                        "dracs": [(costat, 0.25, 0.75, 1.0)], "embut": (costat, 0.15, 0.85),
                        "centre": (costat, 0.5), "entrada": visio.mig(cfg["linies"][costat]), "pes": 2})
    if not any(o["nom"] == "meitat feble" for o in opcions):
        opcions.append({**pla, "pes": 2})      # el costat és equilibrat: escampar també és bona opció
    if opcions:
        opcions.sort(key=lambda o: -o["pes"])
        bones = [o for o in opcions if o["pes"] >= opcions[0]["pes"] - 1]
        apres = puntuacio_plans([o["nom"] for o in bones])
        if apres:
            # el que millor ha funcionat fins ara (tenint en compte la dificultat), provant de tant en tant els altres
            pla = max(bones, key=lambda o: apres[o["nom"]][0] + o["pes"] * 3 + random.uniform(0, 2))
            v, n = apres[pla["nom"]]
            pla = {**pla, "text": pla["text"] + (f"  [après: provat {n} cops]" if n else "  [encara no provat: el provo]")}
        else:
            pla = random.choice(bones)
    return pla


def executar_atac(costat, an, fons):
    usos_encanteri.clear()
    zona_roja.update(mask=None, dist=None)
    estat_atac.clear()
    estat_atac["nucli"] = an.get("nucli")
    dolents.clear()          # la zona vermella canvia a cada base; la profunditat bona no
    bons.clear()
    # Objectiu: creuar tota la base fins al costat oposat (per al 100%), passant pel nucli
    if an.get("costats", {}).get(costat, {}).get("objectiu"):
        obj = an["costats"][costat]["objectiu"]
    else:
        obj = visio.mig(cfg["linies"][OPOSAT[costat]])
    an["objectiu"] = obj
    events = []   # (moment, funció) per a les habilitats

    def habilitat(s, quan):
        events.append((quan, lambda s=s: (triar_slot(s), log(f"   Habilitat: {s['nom']}"))))

    primera_tropa = (slots_per_rol("drac") + slots_per_rol("globus") + slots_per_rol("tanc") +
                     [x for x in cfg["slots"] if x.get("tipus") == "tropa" and not x.get("absent")])
    if primera_tropa:
        sondejar_zona_roja(primera_tropa[0])
    pla = triar_pla(an, costat)
    an["pla"] = pla["nom"]
    log(f"   Pla: {pla['text']}")
    ultim_costat[0] = costat
    ec, e0, e1 = pla["embut"]
    cc, ct = pla["centre"]

    # --- 1. Embut: herois terrestres a les dues puntes de la zona d'entrada
    pendents = []
    for i, s in enumerate(slots_per_rol("embut")):
        if llencar_un(s, ec, e0 if i % 2 == 0 else e1, rapid=True):
            if s.get("habilitat"):
                habilitat(s, time.time() + s["habilitat"])
        else:
            pendents.append(s)          # ho tornarem a provar després dels dracs
    for s in slots_per_rol("neteja"):
        meitat = s.get("quantitat", 4) // 2
        llencar_tropes(s, ec, meitat, max(0.0, e0 - 0.08), e0 + 0.07)
        llencar_tropes(s, ec, s.get("quantitat", 4) - meitat, e1 - 0.07, min(1.0, e1 + 0.08))
    dormir(cfg.get("espera_embut", 1.5))

    # --- 2. Força principal segons el pla
    inici = time.time()
    for s in slots_per_rol("tanc"):                  # els tancs primer, perquè rebin els cops
        llencar_tropes(s, cc, s.get("quantitat", 5), ct - 0.15, ct + 0.15)
    if slots_per_rol("tanc"):
        dormir(2.5)
    for s in slots_per_rol("drac"):
        t0 = time.time()
        total_d = s.get("quantitat", 10)
        n = 0
        for k, (dc, d0, d1, frac) in enumerate(pla["dracs"]):
            quants = total_d - n if k == len(pla["dracs"]) - 1 else max(1, round(total_d * frac))
            n += llencar_tropes(s, dc, quants, d0, d1)
        zones = " + ".join(dc for dc, *_ in pla["dracs"])
        log(f"   {s['nom']}: {n} llençats ({zones}, {time.time() - t0:.1f} s)")
    setge_ok = {}
    for s in slots_per_rol("setge"):                 # el dirigible amb els dracs, abans dels herois
        a, b = cfg["linies"][costat]
        _, t = visio.dist_segment(an.get("nucli") or tuple(cfg["centre"]), a, b)
        setge_ok[id(s)] = llencar_setge(s, costat, min(max(t, 0.2), 0.8))
    mode, classes, _ = objectiu()
    for s in slots_per_rol("globus"):
        # els globus van a buscar defenses: cap als edificis dels logros, o la defensa aèria més propera
        tg = _t_objectiu(an, cc, classes) if mode == "logros" and classes else None
        tg = tg if tg is not None else _t_objectiu(an, cc, ["AD", "Inferno", "Scattershot"])
        if tg is None:
            tg = ct
        tg = min(max(tg, 0.15), 0.85)
        t0 = time.time()
        n = llencar_tropes(s, cc, s.get("quantitat", 4), tg - 0.15, tg + 0.15)
        log(f"   {s['nom']}: {n} llençats cap a t={tg:.2f} ({time.time() - t0:.1f} s){'' if slot_buit(s) else ' -- en queden!'}")
    for s in slots_per_rol("suport"):
        llencar_tropes(s, cc, s.get("quantitat", 5), ct - 0.2, ct + 0.2)
    for s in slots_per_rol("heroi") + slots_per_rol("heroi_aire"):
        if llencar_un(s, cc, ct) and s.get("habilitat"):
            habilitat(s, time.time() + s["habilitat"])
    centinela = slots_per_rol("centinela")
    for s in centinela:
        llencar_un(s, cc, ct)
    for s in pendents:
        if llencar_un(s, cc, ct) and s.get("habilitat"):
            habilitat(s, time.time() + s["habilitat"])
    for s in slots_per_rol("setge"):                 # segon intent si abans no ha pogut
        if not setge_ok.get(id(s)):
            llencar_setge(s, costat, 0.5)

    # --- 3. Fase reactiva: seguir els dracs i tirar encanteris on són
    fase_reactiva(an, fons, obj, inici, events, centinela, pla["entrada"])

    # Si ha quedat alguna tropa sense llençar, la tirem pel mateix costat (només si la batalla continua)
    for s in cfg["slots"]:
        if veure("tornar") or estat_ui.get("dany") == 100:
            break
        if s["tipus"] == "tropa" and not s.get("absent") and not slot_buit(s):
            log(f"   {s['nom']}: en quedaven sense llençar, les tiro ara")
            llencar_tropes(s, costat, 5, 0.2, 0.8)


RADI = {"Inferno": 0.20, "Scattershot": 0.21, "AD": 0.21, "monolith": 0.18, "Eagle": 0.30,
        "AirSweeper": 0.20, "WizzTower": 0.15, "Xbow": 0.22, "multi-archer-tower": 0.19}
VEGADES = {"Inferno": 2, "Eagle": 1, "Scattershot": 1, "monolith": 1, "AD": 1,
           "AirSweeper": 1, "WizzTower": 1, "Xbow": 1, "multi-archer-tower": 1}
PRIORITAT = ["Inferno", "Eagle", "Scattershot", "monolith", "AD", "AirSweeper", "Xbow", "multi-archer-tower", "WizzTower"]
SECUNDARIES = {"AirSweeper", "WizzTower", "Xbow", "multi-archer-tower"}


def n_congs_restants(congs):
    return sum(0 if slot_buit(s) else 1 for s in congs) * 2   # aproximat (no llegim el número)


def fase_reactiva(an, fons, obj, inici, events, centinela, entrada=None):
    furies = slots_per_rol("furia")
    congs = slots_per_rol("congelacio") + slots_per_rol("dany")
    congs_cc = slots_per_rol("congelacio_cc")
    gastat = {id(s): False for s in furies + congs + congs_cc}
    defs = []
    for d in an.get("defenses") or []:
        if d["classe"] in VEGADES:
            defs.append({**d, "queden": VEGADES[d["classe"]], "propera": 0})
    defs.sort(key=lambda d: PRIORITAT.index(d["classe"]))
    ult_furia_t, ult_furia_p = -99, None
    n_furies_restants = [sum(c.get("quantitat") or 0 for c in (estat_ui.get("exercit_pantalla") or [])
                             if c.get("id") == "furia" and c.get("categoria") == "encanteri") or 3 * len(furies)]
    ult_cong_t = -99
    gels = []                      # (x, y, moment) de les congelacions tirades
    centinela_feta = not centinela
    sense_dracs = 0
    t_perdut, p_perdut = time.time(), entrada
    quiet_des_de, ult_p = time.time(), None
    on_eren = entrada          # els dracs comencen al costat per on els hem llençat
    fi = time.time() + 150
    ult_check_final = 0

    def disponible(llista):
        for s in llista:
            if not gastat[id(s)]:
                mx = maxim_usos(s)
                if slot_buit(s) or (mx and usos_encanteri.get(id(s), 0) >= mx):
                    gastat[id(s)] = True
                    continue
                return s
        return None

    while time.time() < fi:
        ara = time.time()
        for e in [e for e in events if e[0] <= ara]:
            e[1]()
            events.remove(e)
        if ara - ult_check_final > 2:
            ult_check_final = ara
            if veure("tornar"):
                return
        img = fin.captura()
        d_ara = visio.llegir_dany(img)
        if d_ara is not None:
            estat_ui["dany"] = d_ara
        e_ara = visio.llegir_estrelles(img)
        if e_ara is not None:
            estat_ui["estrelles"] = max(estat_ui.get("estrelles") or 0, e_ara)
        gels = [g for g in gels if ara - g[2] < 7]
        if d_ara == 100:
            return
        e = visio.eixam(img, fons, [(g[0], g[1], 0.12) for g in gels], on_eren)
        if e is None:
            sense_dracs += 1
            if on_eren is None or sense_dracs < 3:
                dormir(0.35)
                continue
            # No els veig (fum, efectes, en queden pocs...): estimo que continuen avançant cap a l'objectiu
            if sense_dracs == 3:
                t_perdut, p_perdut = ara, on_eren
                log("   (no veig bé els dracs: segueixo el camí previst)")
            avanc = min(1.0, (ara - t_perdut) * cfg.get("velocitat_estimada", 0.02) / max(0.05, visio._d(p_perdut, obj)))
            p = visio.lerp(p_perdut, obj, avanc)
        else:
            sense_dracs = 0
            p = (e[0], e[1])
            on_eren = p
        if ult_p is None or visio._d(p, ult_p) > 0.03:
            quiet_des_de, ult_p = ara, p
        cap_endavant = visio.lerp(p, obj, 0.12)

        # Gran Centinela: el llibre quan els dracs arriben a les defenses
        if not centinela_feta and (ara - inici > 12 or any(visio._d(p, (d["x"], d["y"])) < 0.22 for d in defs)):
            for s in centinela:
                triar_slot(s)
                log(f"   Habilitat: {s['nom']} (protegeix els dracs)")
            centinela_feta = True

        # Fúria a sobre dels dracs (una mica endavant), espaiades
        f = disponible(furies)
        nucli = an.get("nucli") or tuple(cfg["centre"])
        # l'última fúria la guardem per quan els dracs arribin al nucli (allà hi ha les defenses fortes)
        guardar = f is not None and len(furies) == 1 and n_furies_restants[0] <= 1 and \
            visio._d(p, nucli) > 0.20 and ara - inici < 70
        if f and not guardar and ara - inici > 3 and ara - ult_furia_t > cfg.get("interval_furia", 8) and \
                (ult_furia_p is None or visio._d(p, ult_furia_p) > 0.05 or ara - ult_furia_t > 13):
            tirar_encanteri(f, cap_endavant, "sobre els dracs")
            n_furies_restants[0] -= 1
            visio.desar_encanteri(img, "FURIA", p, cap_endavant, defs)
            ult_furia_t, ult_furia_p = ara, p
            dormir(0.2)
            continue

        # Congelació a la defensa perillosa quan els dracs hi arriben
        fet = False
        # les secundàries només si ja no queda cap principal per congelar més endavant
        principals_pendents = any(d["queden"] > 0 and d["classe"] not in SECUNDARIES for d in defs)
        for d in defs:
            if d["queden"] <= 0 or ara < d["propera"]:
                continue
            if d["classe"] in SECUNDARIES and (principals_pendents and n_congs_restants(congs) <= 2):
                continue
            if ara - ult_cong_t < 2.5:
                break
            radi = RADI[d["classe"]] * (0.7 if sense_dracs >= 3 else 1.0)   # si no els veig, més prudent
            if visio._d(p, (d["x"], d["y"])) < radi:
                s = disponible(congs_cc) if d["classe"] == "Eagle" else None
                s = s or disponible(congs)
                if s:
                    tirar_encanteri(s, (d["x"], d["y"]), f"-> {d['classe']}")
                    visio.desar_encanteri(img, f"GEL -> {d['classe']}", p, (d["x"], d["y"]), defs)
                    gels.append((d["x"], d["y"], ara))
                    d["queden"] -= 1
                    d["propera"] = ara + 4.5
                    ult_cong_t = ara
                    fet = True
                break
        # Sense IA: si els dracs estan encallats una estona, congelació davant seu
        if not fet and not defs and ara - quiet_des_de > 4 and ara - ult_cong_t > 7:
            s = disponible(congs) or disponible(congs_cc)
            if s:
                g = visio.lerp(p, obj, 0.2)
                tirar_encanteri(s, g, "davant dels dracs (encallats)")
                visio.desar_encanteri(img, "GEL (encallats)", p, g, defs)
                gels.append((g[0], g[1], ara))
                ult_cong_t = ara
        if not disponible(furies) and not disponible(congs) and not disponible(congs_cc) and centinela_feta and not events:
            break
        dormir(0.35)

    for quan, f in sorted(events, key=lambda e: e[0]):   # habilitats pendents
        dormir(max(0, quan - time.time()))
        f()


# ================================================================== decisió
def carregar_historial():
    try:
        with open(FITXER_HISTORIAL, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def desar_historial(h):
    os.makedirs(os.path.dirname(FITXER_HISTORIAL), exist_ok=True)
    with open(FITXER_HISTORIAL, "w", encoding="utf-8") as f:
        json.dump(h[-200:], f)


historial = carregar_historial()


OBJECTIUS_LOGROS = {"Mortar": "morters", "Xbow": "ballestes", "Inferno": "torres infernals",
                    "Eagle": "àguiles", "Scattershot": "catapultes", "spell-tower": "torres d'encanteris",
                    "AD": "defenses aèries", "WizzTower": "torres de mag", "AirSweeper": "escombradores",
                    "monolith": "monòlits", "BombTower": "torres bomba", "Canon": "canons"}


def objectiu():
    o = cfg.get("objectiu", {})
    return o.get("mode", "estrelles"), o.get("logros", []), o.get("logros_minim", 2)


def objectius_al_cami(an, costat, classes):
    """Quants edificis de les classes buscades queden a prop del camí d'aquest costat."""
    if not an.get("defenses"):
        return 0
    entrada = visio.mig(cfg["linies"][costat])
    sortida = visio.mig(cfg["linies"][OPOSAT[costat]])
    nucli = an.get("nucli") or tuple(cfg["centre"])
    n = 0.0
    for d in an["defenses"]:
        if d["classe"] in classes:
            dd = min(visio.dist_segment((d["x"], d["y"]), entrada, nucli)[0],
                     visio.dist_segment((d["x"], d["y"]), nucli, sortida)[0])
            n += 1.0 if dd < 0.18 else 0.4      # els de lluny potser també hi arriben
    return n


def valorar(an):
    """Retorna (atacar?, costat, text explicatiu, motius) segons l'objectiu triat."""
    d = cfg.get("decisio", {})
    mode, classes, minim_logros = objectiu()
    oro, eli, fosc = an["boti"]
    motius = []
    boti_ok = True
    boti_minim = d.get("boti_minim", 600000)
    if mode == "boti":
        boti_minim = int(boti_minim * 1.6)
    elif mode == "logros":
        boti_minim = 0
    if oro is not None and eli is not None and boti_minim:
        total = oro + eli
        boti_ok = total >= boti_minim
        if not boti_ok:
            motius.append(f"poc botí ({num(total)} < {num(boti_minim)})")
    costat = cfg.get("costat_atac", "SE")
    estimacio = "sense IA (només miro el botí)"
    dificultat_ok = True
    logros_ok = True
    if an.get("millor"):
        costat = an["millor"]
        if mode == "logros" and classes:
            # triem el costat que passa per més edificis dels que vols, sense que sigui un suïcidi
            puntuacio = {c: v["amenaca"] - 2.5 * objectius_al_cami(an, c, classes) for c, v in an["costats"].items()}
            costat = min(puntuacio, key=puntuacio.get)
            hi_ha = sum(1 for x in an["defenses"] if x["classe"] in classes)
            noms = ", ".join(f"{sum(1 for x in an['defenses'] if x['classe'] == c)} {OBJECTIUS_LOGROS.get(c, c)}"
                             for c in classes if any(x["classe"] == c for x in an["defenses"]))
            log(f"   Logros: {noms or 'cap edifici dels que busques'}")
            logros_ok = hi_ha >= minim_logros
            if not logros_ok:
                motius.append(f"només {hi_ha} edificis dels que busques (mínim {minim_logros})")
        else:
            puntuacio = {c: v["amenaca"] for c, v in an["costats"].items()}
        # Si hi ha costats pràcticament igual de bons, no repetim sempre el mateix
        m = puntuacio[costat]
        empats = [c for c, v in puntuacio.items() if v <= m + max(0.4, abs(m) * 0.06)]
        if len(empats) > 1:
            opcions = [c for c in empats if c != ultim_costat[0]] or empats
            costat = random.choice(opcions)
            an["empat"] = empats
        am = an["costats"][costat]["amenaca"]
        anteriors = [x for x in historial[-60:] if x is not None]
        n_apr = d.get("bases_aprenentatge", 5)
        perc_max = d.get("percentil_maxim", 40)
        if mode == "boti":
            perc_max = min(90, perc_max + 25)      # per al botí no cal 3 estrelles
        elif mode == "logros":
            perc_max = min(90, perc_max + 15)
        if len(anteriors) >= n_apr:
            percentil = sum(1 for x in anteriors if x < am) / len(anteriors) * 100
            dificultat_ok = percentil <= perc_max
            if percentil <= 20:
                estimacio = "MOLT BONA (3 estrelles possibles)"
            elif percentil <= 40:
                estimacio = "BONA (2-3 estrelles)"
            elif percentil <= 65:
                estimacio = "NORMAL (2 estrelles)"
            else:
                estimacio = "DIFÍCIL (1-2 estrelles)"
            estimacio += f"  [perill {am}: més fàcil que el {100 - percentil:.0f}% de les bases vistes; ataco si és més fàcil que el {100 - perc_max}%]"
        else:
            dificultat_ok = am <= d.get("amenaca_maxima", 5.0)
            estimacio = ("BONA" if dificultat_ok else "DIFÍCIL") + \
                f"  (perill {am} / màx {d.get('amenaca_maxima', 5.0)}; aprenent: {len(anteriors)}/{n_apr} bases)"
        historial.append(an["costats"][an["millor"]]["amenaca"])
        desar_historial(historial)
        if not dificultat_ok:
            motius.append("base massa forta")
    elif mode == "logros":
        motius.append("sense IA no puc veure els edificis")
    nom_mode = {"estrelles": "3 estrelles", "boti": "botí", "logros": "logros"}.get(mode, mode)
    estimacio = f"[{nom_mode}] " + estimacio
    return boti_ok and dificultat_ok and logros_ok, costat, estimacio, motius


def mostrar_analisi(an, costat, estimacio):
    oro, eli, fosc = an["boti"]
    log(f"   Botí: {num(oro)} or | {num(eli)} elixir | {num(fosc)} fosc")
    if an.get("defenses") is not None:
        compte = {}
        for d in an["defenses"]:
            compte[d["classe"]] = compte.get(d["classe"], 0) + 1
        imp = [f"{compte[k]} {k}" for k in ("AD", "Inferno", "Scattershot", "Eagle", "AirSweeper", "monolith") if k in compte]
        log(f"   Defenses aèries vistes: {', '.join(imp) if imp else 'cap'}  (amenaça total {an['amenaca_total']})")
        txt = "  ".join(f"{c}:{v['amenaca']}" for c, v in an["costats"].items())
        emp = an.get("empat")
        log(f"   Perill per costat: {txt}  -> ataco per {costat}" +
            (f" (gairebé iguals: {', '.join(emp)}; vario)" if emp else ""))
        log(f"   Ajuntament: {'trobat' if an.get('th') else 'no trobat (apunto al centre)'}")
    log(f"   Valoració: {estimacio}")


# ================================================================== bucle principal
def atacar_base(r_seg, saltades):
    dormir(0.3)
    allunyar(fin, cfg.get("zoom", {}))
    img = fin.captura()
    visio.desar_crua(img, "principal")             # per poder reentrenar la IA amb bases reals
    reconeixer_exercit(img)
    t = time.time()
    an = visio.analitzar(img, cfg)
    log(f"   (anàlisi feta en {time.time() - t:.1f} s)")
    atacar, costat, estimacio, motius = valorar(an)
    mostrar_analisi(an, costat, estimacio)
    max_s = cfg.get("decisio", {}).get("max_saltades", 25)
    decisio = "PASSO" if (not atacar and saltades < max_s) else "ATACO"
    estat_ui["base"] = resum_base(an, costat, estimacio, motius, decisio)
    if decisio == "PASSO":
        log(f"   -> PASSO: {', '.join(motius)}  (saltades {saltades + 1}/{max_s})")
        visio.desar_imatge(img, an, cfg, costat, "PASSO")
        estat_ui["saltades"] += 1
        clic(r_seg[1], r_seg[2])
        return "saltada"
    if not atacar:
        log(f"   -> Ja he saltat {max_s} bases: ataco igualment")
    visio.desar_imatge(img, an, cfg, costat, f"ATACO per {costat}")
    recursos_ini = visio.llegir_recursos(img)
    t_atac = time.time()
    estat_ui["dany"] = 0
    estat_ui["estrelles"] = 0
    fase(f"Atacant pel costat {costat}")
    log(f"ATACANT pel costat {costat}!")
    executar_atac(costat, an, img)
    log("   Tot llençat. Espero el final de la batalla...")
    fase("Esperant el final de la batalla")
    recursos_fi = esperar_final(200)
    guardar_atac(an, costat, estimacio, recursos_ini, recursos_fi, time.time() - t_atac)
    return "atacada"


def esperar_final(timeout):
    """Espera el botó VOLVER mentre va llegint el % i el teu botí."""
    fi = time.time() + timeout
    recursos = {}
    while time.time() < fi:
        img = fin.captura()
        d = visio.llegir_dany(img)
        if d is not None:
            estat_ui["dany"] = d
        e = visio.llegir_estrelles(img)
        if e is not None:
            estat_ui["estrelles"] = max(estat_ui.get("estrelles") or 0, e)
        r = visio.llegir_recursos(img)
        if r.get("or") and r.get("elixir"):
            recursos = r
        b = visio.llegir_boti(img)
        if b[0] is not None and b[1] is not None:
            recursos["boti"] = b
        if veure("tornar"):
            return recursos
        dormir(1)
    log("   No veig el botó VOLVER, continuo igualment")
    return recursos


def resum_base(an, costat, estimacio, motius, decisio):
    compte = {}
    for d in an.get("defenses") or []:
        compte[d["classe"]] = compte.get(d["classe"], 0) + 1
    return {"hora": datetime.now().strftime("%H:%M:%S"), "boti": list(an["boti"]), "costat": costat,
            "perill": {c: v["amenaca"] for c, v in an.get("costats", {}).items()},
            "defenses": compte, "ia": an.get("defenses") is not None, "th": bool(an.get("th")),
            "valoracio": estimacio, "motius": motius, "decisio": decisio, "imatge": time.time()}


def guardar_atac(an, costat, estimacio, ini, fi_rec, durada):
    guany = {}
    boti_ini, boti_fi = an["boti"], fi_rec.get("boti")
    for i, k in enumerate(("or", "elixir")):
        g = None
        # 1) el que ha baixat el botí de la base enemiga (el més fiable)
        if boti_fi and boti_ini[i] is not None and boti_fi[i] is not None and 0 <= boti_ini[i] - boti_fi[i] <= boti_ini[i]:
            g = boti_ini[i] - boti_fi[i]
        # 2) si no, el que han pujat els teus magatzems
        a, b = ini.get(k), fi_rec.get(k)
        if g is None and a is not None and b is not None and 0 <= b - a < 5_000_000:
            g = b - a
        guany[k] = g
    log(f"   (lectures: botí {boti_ini} -> {boti_fi} | teu or {ini.get('or')} -> {fi_rec.get('or')})")
    dany = estat_ui.get("dany")
    if dany == 100:
        estat_ui["estrelles"] = 3
    reg = {"ts": time.time(), "data": datetime.now().strftime("%Y-%m-%d"), "hora": datetime.now().strftime("%H:%M"),
           "costat": costat, "dany": dany, "estrelles": estat_ui.get("estrelles"), "or": guany["or"], "elixir": guany["elixir"],
           "boti_base": list(an["boti"]), "valoracio": estimacio.split("  ")[0], "durada": round(durada),
           "pla": an.get("pla"), "amenaca": (an.get("costats") or {}).get(costat, {}).get("amenaca"),
           "objectiu": objectiu()[0]}
    estat_ui["atacs"] += 1
    if dany is not None:
        estat_ui["danys"].append(dany)
    estat_ui["or"] += guany["or"] or 0
    estat_ui["elixir"] += guany["elixir"] or 0
    log(f"   Resultat: {estat_ui.get('estrelles', '?')} estrelles, {dany if dany is not None else '?'}% de destrucció | +{num(guany['or'])} or | +{num(guany['elixir'])} elixir")
    try:
        os.makedirs(os.path.dirname(FITXER_ATACS), exist_ok=True)
        try:
            with open(FITXER_ATACS, encoding="utf-8") as f:
                tots = json.load(f)
        except Exception:
            tots = []
        tots.append(reg)
        with open(FITXER_ATACS, "w", encoding="utf-8") as f:
            json.dump(tots[-500:], f, ensure_ascii=False)
    except Exception:
        pass


def bucle():
    lim = cfg.get("limits", {})
    inici = time.time()
    atacs = saltades = 0
    ult_conegut = time.time()
    ult_esc = 0
    avis_fin = False
    print()
    print("  " + "=" * 60)
    print("   BOT EN MARXA" + ("   (IA de defenses: ACTIVADA)" if visio.model() else "   (IA de defenses: no instal·lada)"))
    print("   F10 = pausa / continuar      F12 = aturar")
    print("   Emergència: porta el ratolí a la cantonada de dalt a l'esquerra")
    print("   No toquis el ratolí mentre funciona.")
    print("   Aquesta finestra es minimitzarà per no tapar el joc.")
    print("   Per veure què fa: prem F10 (pausa) i la finestra tornarà a sortir.")
    print("   També ho anota tot a analisi\\registre.txt")
    print("  " + "=" * 60 + "\n")
    if visio.model():
        print("   Preparant la IA...", flush=True)
        try:
            visio.detectar(fin.captura())
        except Exception as e:
            print(f"   (La IA ha donat un error: {e})")
    for i in (3, 2, 1):
        print(f"   Començo en {i}...", flush=True)
        time.sleep(1)
    _amagar()
    fin.activar()
    estat_ui.update({"en_marxa": True, "inici": time.time(), "atacs": 0, "saltades": 0, "or": 0, "elixir": 0, "danys": []})
    while True:
        dormir(0.4)
        if lim.get("max_atacs") and atacs >= lim["max_atacs"]:
            log(f"Ja he fet els {atacs} atacs que volies. Paro.")
            return
        if lim.get("max_minuts") and time.time() - inici > lim["max_minuts"] * 60:
            log(f"Ja han passat {lim['max_minuts']} minuts. Paro. Atacs fets: {atacs}")
            return
        if not fin.actualitzar():
            fase("No trobo el joc")
            if not avis_fin:
                log("No trobo la finestra del Clash of Clans. Està obert?")
                avis_fin = True
            dormir(3)
            continue
        avis_fin = False

        r = mirar()
        ok = {k: v for k, v in r.items() if v and v[0] >= LL}

        if "tornar" in ok:
            fase("Tornant al poble")
            clic(ok["tornar"][1], ok["tornar"][2])
            atacs += 1
            saltades = 0
            log(f"ATAC #{atacs} ACABAT  (porto {(time.time() - inici) / 60:.0f} min)\n")
            dormir(random.uniform(*lim.get("pausa_entre_atacs", [3, 7])))
        elif "seguent" in ok:
            fase(f"Analitzant la base #{saltades + 1}")
            log(f"Base enemiga #{saltades + 1}: analitzant...")
            try:
                resultat = atacar_base(ok["seguent"], saltades)
            except (Aturat, pyautogui.FailSafeException):
                raise
            except Exception:
                import traceback
                log("ERROR durant l'atac (continuo amb el següent):")
                for l in traceback.format_exc().splitlines():
                    log("   " + l)
                resultat = "error"
                fase("Esperant el final de la batalla")
                esperar_final(200)          # la batalla continua: esperem el botó VOLVER
            if resultat == "saltada":
                saltades += 1
                dormir(1)
                esperar("seguent", 20)
        elif "atacar" in ok:
            fase("Entrant a la batalla")
            llegir_exercit(ok["atacar"])
            log("Pantalla de l'exèrcit -> clico ATACAR")
            clic(ok["atacar"][1], ok["atacar"][2])
            dormir(1.5)
        elif "buscar" in ok:
            fase("Buscant una base")
            log("Clico BUSCAR BATALLA. Esperant una base...")
            clic(ok["buscar"][1], ok["buscar"][2])
            dormir(2)
        elif "batalla" in ok:
            fase("Al poble")
            log("Sóc al poble -> clico BATALLA")
            clic(ok["batalla"][1], ok["batalla"][2])
            dormir(1.5)
        else:
            if aldea_actual() == "constructor" and aldea_confirmada() == "constructor":
                raise CanviAldea("constructor")
            perdut = time.time() - ult_conegut
            if perdut > 25 and time.time() - ult_esc > 15:
                log("No reconec aquesta pantalla. Premo ESC per tancar finestres emergents.")
                fin.activar()
                fin.tecla("esc")
                ult_esc = time.time()
            if perdut > 300:
                log("Fa 5 minuts que no reconec res. Mira què passa al joc (F12 per aturar).")
                ult_conegut = time.time()
            continue
        ult_conegut = time.time()


# ================================================================== modes de prova
def mode_prova():
    print("\n  MODE PROVA - no clica res, només mira la pantalla del joc.")
    print("  Ves passant per les pantalles del joc i mira que es marqui el botó correcte.")
    print("  Cada botó ha de treure 0.80 o més quan és a la pantalla. Ctrl+C per sortir.\n")
    while True:
        if not fin.actualitzar():
            print("  No trobo la finestra del joc...")
        else:
            r = mirar()
            vist = [NOM_BOTO[k] + f" ({v[0]:.2f})" for k, v in r.items() if v and v[0] >= LL]
            millor = max(((v[0] if v else 0), k) for k, v in r.items())
            if vist:
                print(f"  VEIG:  {', '.join(vist)}", flush=True)
            else:
                print(f"  Cap botó conegut  (el que més s'hi assembla: {NOM_BOTO[millor[1]]} {millor[0]:.2f})", flush=True)
        time.sleep(1)


def mode_punts():
    print("\n  Ensenyo on llençaria les tropes (NO clica).")
    print("  Has de tenir una BASE ENEMIGA a la pantalla (abans de llençar res).\n")
    input("  Prem Enter quan estigui...")
    _amagar()
    fin.activar()
    allunyar(fin, cfg.get("zoom", {}))
    for c in ["NE", "SE", "SO", "NO"]:
        print(f"  Costat {c}")
        for t, endins, p in candidats(c)[::6]:
            fin.moure(*fin.a_pantalla(*p), duration=0.2)
    fin.moure(*fin.a_pantalla(*cfg["centre"]), duration=0.4)
    _mostrar()
    print("\n  Els punts han de quedar a l'herba de fora, lluny dels edificis.")
    print("  Si no et van bé, obre AJUSTAR.bat -> opció 2.")


def mode_analitzar():
    print("\n  ANALITZAR BASE (no ataca).")
    print("  Has de tenir una BASE ENEMIGA a la pantalla.\n")
    input("  Prem Enter quan estigui...")
    _amagar()
    fin.activar()
    allunyar(fin, cfg.get("zoom", {}))
    img = fin.captura()
    _mostrar()
    reconeixer_exercit(img)
    an = visio.analitzar(img, cfg)
    _, costat, estimacio, _ = valorar(an)
    mostrar_analisi(an, costat, estimacio)
    visio.desar_imatge(img, an, cfg, costat, f"Atacaria per {costat}")
    ruta = os.path.join(BASE, "analisi", "ultima.jpg")
    print(f"\n  Imatge amb l'anàlisi desada a: {ruta}")
    try:
        os.startfile(ruta)
    except Exception:
        pass


# ================================================================== per a la interfície (app.py)
def analitzar_ara():
    """Analitza la base que hi ha a la pantalla (sense atacar). Retorna el resum."""
    if not fin.actualitzar():
        return {"error": "No trobo la finestra del Clash of Clans. Obre el joc."}
    _amagar()
    try:
        fin.activar()
        allunyar(fin, cfg.get("zoom", {}))
        img = fin.captura()
    finally:
        _mostrar()
    if not mirar(["seguent"]).get("seguent") or mirar(["seguent"])["seguent"][0] < LL:
        aviso = "No veig el botó SIGUIENTE: segur que hi ha una base enemiga a la pantalla?"
    else:
        aviso = None
    reconeixer_exercit(img)
    an = visio.analitzar(img, cfg)
    _, costat, estimacio, motius = valorar(an)
    mostrar_analisi(an, costat, estimacio)
    visio.desar_imatge(img, an, cfg, costat, f"Atacaria per {costat}")
    estat_ui["base"] = resum_base(an, costat, estimacio, motius, "ANÀLISI")
    estat_ui["base"]["avis"] = aviso
    return estat_ui["base"]


def prova_ara():
    """Mira una vegada quins botons es veuen a la pantalla del joc."""
    if not fin.actualitzar():
        return {"error": "No trobo la finestra del Clash of Clans. Obre el joc."}
    _amagar()
    try:
        fin.activar()
        time.sleep(0.4)
        r = mirar()
        img = fin.captura()
    finally:
        _mostrar()
    trobats = visio.detectar_slots(img, escala_base())
    return {"botons": {NOM_BOTO[k]: round(v[0], 2) if v else 0 for k, v in r.items()}, "llindar": LL,
            "exercit": sorted(trobats.keys()), "finestra": list(fin.rect)}


def punts_ara():
    if not fin.actualitzar():
        return {"error": "No trobo la finestra del Clash of Clans."}
    _amagar()
    try:
        fin.activar()
        allunyar(fin, cfg.get("zoom", {}))
        for c in ["NE", "SE", "SO", "NO"]:
            for t, endins, p in candidats(c)[::6]:
                fin.moure(*fin.a_pantalla(*p), duration=0.15)
    finally:
        _mostrar()
    return {"ok": True}


if __name__ == "__main__":
    if not fin.w:
        print(f"\n  No trobo cap finestra que es digui '{cfg['finestra']}'.")
        print("  Obre el Clash of Clans primer. Finestres obertes ara mateix:")
        for t in titols_finestres():
            print("     -", t)
        print("\n  Si el joc té un altre nom, canvia'l a AJUSTAR.bat -> opció 6.")
        input("\n  Prem Enter per tancar...")
        sys.exit()
    x, y, w, h = fin.rect
    if abs(w / h - 16 / 9) > 0.05:
        print(f"\n  AVÍS: la finestra del joc fa {w}x{h} i no és 16:9.")
        print("  Posa el joc a pantalla completa (F11) o els punts poden quedar desplaçats.\n")
    if "--prova" in sys.argv:
        try:
            mode_prova()
        except KeyboardInterrupt:
            pass
    elif "--punts" in sys.argv:
        mode_punts()
        input("\n  Prem Enter per tancar...")
    elif "--analitzar" in sys.argv:
        mode_analitzar()
        input("\n  Prem Enter per tancar...")
    else:
        lis = keyboard.Listener(on_press=_on_press)
        lis.daemon = True
        lis.start()
        try:
            bucle()
        except Aturat:
            log("Bot aturat.")
        except pyautogui.FailSafeException:
            log("Aturada d'emergència (has portat el ratolí a la cantonada).")
        except Exception:
            import traceback
            log("ERROR: el bot s'ha aturat. Envia aquesta finestra (o analisi\\registre.txt):")
            for l in traceback.format_exc().splitlines():
                log("   " + l)
        _mostrar()
        input("\n  Prem Enter per tancar...")
